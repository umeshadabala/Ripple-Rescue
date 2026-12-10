"""Open-Meteo weather provider with TTL cache, stale-on-error retention, and deterministic fallback."""

import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import httpx

from backend.app.core.config import Settings
from backend.app.models.domain import Coordinates, SeverityTier, WeatherObservation

WMO_CODE_LABELS: Dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def detect_weather_hazards(
    temp_c: float, precipitation_mm: float, wind_kmh: float, weather_code: int
) -> List[str]:
    """Identify meteorological hazards from retrieved indicators."""
    hazards: List[str] = []
    if precipitation_mm >= 15.0 or weather_code in {65, 82}:
        hazards.append("Heavy Rainfall")
    elif precipitation_mm >= 4.0 or weather_code in {63, 81}:
        hazards.append("Moderate-to-Heavy Rain")
    if wind_kmh >= 55.0:
        hazards.append("Severe Gale Wind")
    elif wind_kmh >= 35.0:
        hazards.append("Strong Surface Wind")
    if temp_c >= 42.0:
        hazards.append("Extreme Heat")
    elif temp_c <= 0.0:
        hazards.append("Freezing Conditions")
    if weather_code >= 95:
        hazards.append("Thunderstorm / Lightning")
    return hazards


def classify_weather_risk(
    precipitation_mm: float,
    wind_speed_kmh: float,
    weather_code: int,
    prob_pct: Optional[int],
    temp_c: float = 28.0,
) -> SeverityTier:
    """Assess meteorological operational risk from forecast parameters."""
    if weather_code >= 95 or precipitation_mm >= 15.0 or wind_speed_kmh >= 55.0 or temp_c >= 44.0:
        return SeverityTier.CRITICAL
    if (
        weather_code in {63, 65, 81, 82}
        or precipitation_mm >= 5.0
        or wind_speed_kmh >= 35.0
        or temp_c >= 41.0
        or (prob_pct is not None and prob_pct >= 80 and precipitation_mm >= 1.5)
    ):
        return SeverityTier.HIGH
    if weather_code >= 51 or precipitation_mm >= 0.5 or (prob_pct is not None and prob_pct >= 50):
        return SeverityTier.MODERATE
    return SeverityTier.LOW


class OpenMeteoWeatherProvider:
    """Open-Meteo weather provider with bounded TTL cache and honest stale fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cache: Dict[Tuple[float, float], Tuple[float, WeatherObservation]] = {}

    def clear_cache(self) -> None:
        self._cache.clear()

    async def get_weather(
        self,
        location_name: str,
        coordinates: Coordinates,
        incident_id: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Tuple[WeatherObservation, Optional[str]]:
        key = (round(coordinates.lat, 3), round(coordinates.lon, 3))
        now_mono = time.monotonic()

        cached_entry = self._cache.get(key)
        if (
            not force_refresh
            and cached_entry is not None
            and (now_mono - cached_entry[0]) < self.settings.weather_cache_ttl_seconds
        ):
            cached_obs = cached_entry[1].model_copy(
                update={
                    "location_name": location_name,
                    "incident_id": incident_id,
                    "source": "open-meteo-cached",
                    "is_cached": True,
                    "is_stale": False,
                }
            )
            return cached_obs, None

        params: Dict[str, str | int | float] = {
            "latitude": round(coordinates.lat, 4),
            "longitude": round(coordinates.lon, 4),
            "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
            "hourly": "precipitation_probability",
            "forecast_days": 1,
            "timezone": "UTC",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.external_api_timeout_seconds
            ) as client:
                response = await client.get(self.settings.open_meteo_base_url, params=params)
                response.raise_for_status()
                payload = response.json()

            current = payload.get("current") or {}
            hourly = payload.get("hourly") or {}
            probs = hourly.get("precipitation_probability") or []
            prob_pct = int(probs[0]) if probs and probs[0] is not None else None

            temp_c = float(current.get("temperature_2m", 26.0))
            precip_mm = float(current.get("precipitation", 0.0))
            wind_kmh = float(current.get("wind_speed_10m", 10.0))
            code = int(current.get("weather_code", 0))
            observed_at = str(current.get("time") or datetime.now(timezone.utc).isoformat())
            now_iso = datetime.now(timezone.utc).isoformat()
            summary = WMO_CODE_LABELS.get(code, f"WMO code {code}")
            hazards = detect_weather_hazards(temp_c, precip_mm, wind_kmh, code)
            risk = classify_weather_risk(precip_mm, wind_kmh, code, prob_pct, temp_c)

            obs = WeatherObservation(
                location_name=location_name,
                incident_id=incident_id,
                coordinates=coordinates,
                observed_at=observed_at,
                last_successful_update=now_iso,
                temperature_c=round(temp_c, 1),
                precipitation_mm=round(precip_mm, 2),
                precipitation_probability_pct=prob_pct,
                wind_speed_kmh=round(wind_kmh, 1),
                weather_code=code,
                weather_summary=summary,
                hazards_detected=hazards,
                risk_level=risk,
                source="open-meteo-live",
                is_live=True,
                is_cached=False,
                is_stale=False,
                confidence=0.92,
            )
            self._cache[key] = (now_mono, obs)
            return obs, None
        except Exception as exc:
            if cached_entry is not None:
                stale_obs = cached_entry[1].model_copy(
                    update={
                        "location_name": location_name,
                        "incident_id": incident_id,
                        "source": "open-meteo-cached",
                        "is_live": False,
                        "is_cached": True,
                        "is_stale": True,
                        "confidence": 0.72,
                        "advisory_note": (
                            "Retained last known cached Open-Meteo observation after refresh failure; data may be stale."
                        ),
                    }
                )
                warn = (
                    f"Open-Meteo refresh failed for {location_name} ({type(exc).__name__}); "
                    "serving stale cached observation."
                )
                return stale_obs, warn

            fallback = self._build_fallback(location_name, coordinates, incident_id)
            warn = (
                f"Open-Meteo unavailable for {location_name} ({type(exc).__name__}); "
                "using clearly labelled deterministic fallback."
            )
            return fallback, warn

    def _build_fallback(
        self,
        location_name: str,
        coordinates: Coordinates,
        incident_id: Optional[str],
    ) -> WeatherObservation:
        precip_mm = round(4.5 + (abs(coordinates.lat) % 5.0) * 0.8, 2)
        wind_kmh = 24.0
        temp_c = 26.5
        code = 63
        prob_pct = 70
        return WeatherObservation(
            location_name=location_name,
            incident_id=incident_id,
            coordinates=coordinates,
            observed_at=datetime.now(timezone.utc).isoformat(),
            last_successful_update=None,
            temperature_c=temp_c,
            precipitation_mm=precip_mm,
            precipitation_probability_pct=prob_pct,
            wind_speed_kmh=wind_kmh,
            weather_code=code,
            weather_summary=f"{WMO_CODE_LABELS[code]} (Offline Fallback)",
            hazards_detected=detect_weather_hazards(temp_c, precip_mm, wind_kmh, code),
            risk_level=classify_weather_risk(precip_mm, wind_kmh, code, prob_pct, temp_c),
            source="deterministic-fallback",
            is_live=False,
            is_cached=False,
            is_stale=True,
            confidence=0.50,
            advisory_note=(
                "Deterministic fallback weather used because live Open-Meteo data could not be retrieved. "
                "Does not represent confirmed weather or ground conditions."
            ),
        )
