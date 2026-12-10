"""Open-Meteo weather client with TTL caching, timeout protection, and deterministic fallback."""

import time
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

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


def classify_weather_risk(
    precipitation_mm: float, wind_speed_kmh: float, weather_code: int, prob_pct: Optional[int]
) -> SeverityTier:
    """Assess meteorological operational risk from forecast parameters."""
    if weather_code >= 95 or precipitation_mm >= 15.0 or wind_speed_kmh >= 55.0:
        return SeverityTier.CRITICAL
    if (
        weather_code in {63, 65, 81, 82}
        or precipitation_mm >= 5.0
        or wind_speed_kmh >= 35.0
        or (prob_pct is not None and prob_pct >= 80 and precipitation_mm >= 1.5)
    ):
        return SeverityTier.HIGH
    if weather_code >= 51 or precipitation_mm >= 0.5 or (prob_pct is not None and prob_pct >= 50):
        return SeverityTier.MODERATE
    return SeverityTier.LOW


class WeatherClient:
    """Async Open-Meteo forecast client with bounded in-memory caching."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cache: Dict[Tuple[float, float], Tuple[float, WeatherObservation]] = {}

    def clear_cache(self) -> None:
        """Clear cached weather entries."""
        self._cache.clear()

    async def get_weather(
        self,
        location_name: str,
        coordinates: Coordinates,
        force_refresh: bool = False,
    ) -> Tuple[WeatherObservation, Optional[str]]:
        """Fetch weather observation from Open-Meteo or return deterministic fallback."""
        key = (round(coordinates.lat, 3), round(coordinates.lon, 3))
        now_mono = time.monotonic()

        if not force_refresh and key in self._cache:
            cached_at, cached_obs = self._cache[key]
            if now_mono - cached_at < self.settings.weather_cache_ttl_seconds:
                return cached_obs.model_copy(update={"location_name": location_name}), None

        params = {
            "latitude": round(coordinates.lat, 4),
            "longitude": round(coordinates.lon, 4),
            "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
            "hourly": "precipitation_probability",
            "forecast_days": 1,
            "timezone": "Asia/Kolkata",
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

            temp_c = float(current.get("temperature_2m", 29.0))
            precip_mm = float(current.get("precipitation", 0.0))
            wind_kmh = float(current.get("wind_speed_10m", 12.0))
            code = int(current.get("weather_code", 0))
            observed_at = str(
                current.get("time") or datetime.now(timezone.utc).isoformat()
            )
            summary = WMO_CODE_LABELS.get(code, f"WMO code {code}")
            risk = classify_weather_risk(precip_mm, wind_kmh, code, prob_pct)

            obs = WeatherObservation(
                location_name=location_name,
                coordinates=coordinates,
                observed_at=observed_at,
                temperature_c=round(temp_c, 1),
                precipitation_mm=round(precip_mm, 2),
                precipitation_probability_pct=prob_pct,
                wind_speed_kmh=round(wind_kmh, 1),
                weather_code=code,
                weather_summary=summary,
                risk_level=risk,
                source="open-meteo-live",
                is_live=True,
                confidence=0.92,
            )
            self._cache[key] = (now_mono, obs)
            return obs, None
        except Exception as exc:
            fallback = self._build_fallback(location_name, coordinates)
            warning = f"Open-Meteo unavailable for {location_name} ({type(exc).__name__}); using deterministic fallback."
            return fallback, warning

    def _build_fallback(
        self, location_name: str, coordinates: Coordinates
    ) -> WeatherObservation:
        """Return clearly labelled deterministic meteorological fallback."""
        # Deterministic micro-variation by latitude for reproducible testing
        precip_mm = round(6.4 + abs(coordinates.lat - 16.5) * 12.0, 2)
        wind_kmh = 24.5
        code = 63
        prob_pct = 75
        return WeatherObservation(
            location_name=location_name,
            coordinates=coordinates,
            observed_at=datetime.now(timezone.utc).isoformat(),
            temperature_c=27.8,
            precipitation_mm=precip_mm,
            precipitation_probability_pct=prob_pct,
            wind_speed_kmh=wind_kmh,
            weather_code=code,
            weather_summary=f"{WMO_CODE_LABELS[code]} (Simulated Fallback)",
            risk_level=classify_weather_risk(precip_mm, wind_kmh, code, prob_pct),
            source="deterministic-fallback",
            is_live=False,
            confidence=0.55,
            advisory_note=(
                "Deterministic fallback weather used because live Open-Meteo forecast could not be reached. "
                "Does not represent confirmed ground disaster conditions."
            ),
        )
