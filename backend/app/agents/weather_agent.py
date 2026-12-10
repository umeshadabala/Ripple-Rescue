"""Agent 1: Weather Intelligence via Open-Meteo with caching and safe fallback."""

import asyncio
from typing import Any, Dict, List, Tuple

from backend.app.models.domain import CommunityIncident, WeatherObservation
from backend.app.services.weather_client import WeatherClient


class WeatherIntelligenceAgent:
    agent_id = "AGT-01"
    agent_name = "Weather Intelligence"
    stage_code = "STG-02"
    responsibility = (
        "Retrieve Open-Meteo precipitation, temperature, wind speed, and WMO weather codes; "
        "assess meteorological operational risk without treating forecasts as ground truth."
    )

    def __init__(self, client: WeatherClient) -> None:
        self.client = client

    async def run(
        self, communities: List[CommunityIncident], force_refresh: bool = False
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[WeatherObservation]]:
        if not communities:
            return (
                {"locations_queried": 0, "highest_risk": "LOW"},
                1.0,
                "none",
                "No community coordinates provided for weather assessment.",
                [],
                [],
            )

        tasks = [
            self.client.get_weather(c.name, c.coordinates, force_refresh=force_refresh)
            for c in communities
        ]
        results = await asyncio.gather(*tasks)

        observations: List[WeatherObservation] = []
        warnings: List[str] = []
        for obs, warn in results:
            observations.append(obs)
            if warn:
                warnings.append(warn)

        live_count = sum(1 for o in observations if o.is_live)
        source = (
            "open-meteo-live"
            if live_count == len(observations)
            else ("mixed-live-fallback" if live_count > 0 else "deterministic-fallback")
        )
        avg_conf = round(
            sum(o.confidence for o in observations) / max(1, len(observations)), 2
        )

        risk_rank = {"LOW": 1, "MODERATE": 2, "HIGH": 3, "CRITICAL": 4}
        highest_obs = max(observations, key=lambda o: risk_rank.get(o.risk_level.value, 0))
        max_precip = max(o.precipitation_mm for o in observations)
        max_wind = max(o.wind_speed_kmh for o in observations)

        explanation = (
            f"Assessed {len(observations)} coordinates ({live_count} live Open-Meteo, "
            f"{len(observations) - live_count} fallback). Peak risk {highest_obs.risk_level.value} "
            f"at {highest_obs.location_name} ({max_precip} mm precip, {max_wind} km/h wind). "
            "Advisory forecast only."
        )
        outputs = {
            "locations_assessed": len(observations),
            "live_observations": live_count,
            "highest_risk": highest_obs.risk_level.value,
            "peak_precipitation_mm": max_precip,
            "peak_wind_kmh": max_wind,
        }
        return outputs, avg_conf, source, explanation, warnings, observations
