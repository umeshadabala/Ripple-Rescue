"""Agent 1: Weather Intelligence via Open-Meteo and authoritative NASA EONET disaster feed."""

import asyncio
from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    AffectedCommunity,
    DisasterFeedStatus,
    EmergencyIncident,
    WeatherObservation,
)
from backend.app.providers.base import DisasterFeedProvider, WeatherProvider


class WeatherIntelligenceAgent:
    agent_id = "AGT-01"
    agent_name = "Weather Intelligence"
    stage_code = "STG-01"
    responsibility = (
        "Retrieve coordinate-based Open-Meteo forecasts and public disaster event feeds; "
        "detect rainfall, wind, and temperature hazards without treating forecasts as confirmed impact."
    )

    def __init__(
        self,
        weather_provider: WeatherProvider,
        disaster_feed_provider: DisasterFeedProvider,
    ) -> None:
        self.weather_provider = weather_provider
        self.disaster_feed_provider = disaster_feed_provider

    async def run(
        self,
        incidents: List[EmergencyIncident],
        communities: List[AffectedCommunity],
        force_refresh: bool = False,
    ) -> Tuple[
        Dict[str, Any],
        float,
        str,
        str,
        List[str],
        List[str],
        Tuple[List[WeatherObservation], DisasterFeedStatus],
    ]:
        targets: List[Tuple[str, Any, str | None]] = []
        for inc in incidents:
            targets.append((inc.location_name, inc.coordinates, inc.id))
        for comm in communities:
            targets.append((comm.name, comm.coordinates, comm.incident_id))

        feed_task = self.disaster_feed_provider.get_events(force_refresh=force_refresh)
        if not targets:
            feed_status = await feed_task
            return (
                {
                    "locations_queried": 0,
                    "highest_risk": "LOW",
                    "feed_connected": feed_status.connected,
                },
                1.0,
                "none",
                "No incident or community coordinates provided for weather assessment.",
                [],
                [feed_status.source],
                ([], feed_status),
            )

        wx_tasks = [
            self.weather_provider.get_weather(
                loc_name, coords, incident_id=inc_id, force_refresh=force_refresh
            )
            for loc_name, coords, inc_id in targets
        ]
        results = await asyncio.gather(*wx_tasks)
        feed_status = await feed_task

        observations: List[WeatherObservation] = []
        warnings: List[str] = []
        for obs, warn in results:
            observations.append(obs)
            if warn:
                warnings.append(warn)
        if feed_status.error:
            warnings.append(feed_status.error)

        live_count = sum(1 for o in observations if o.is_live)
        cached_count = sum(1 for o in observations if o.is_cached)
        source = (
            "open-meteo-live"
            if live_count == len(observations)
            else (
                "open-meteo-cached"
                if (live_count + cached_count) == len(observations)
                else (
                    "mixed-live-fallback"
                    if (live_count + cached_count) > 0
                    else "deterministic-fallback"
                )
            )
        )
        avg_conf = round(sum(o.confidence for o in observations) / max(1, len(observations)), 2)

        risk_rank = {"LOW": 1, "MODERATE": 2, "HIGH": 3, "CRITICAL": 4}
        highest_obs = max(observations, key=lambda o: risk_rank.get(o.risk_level.value, 0))
        max_precip = max(o.precipitation_mm for o in observations)
        max_wind = max(o.wind_speed_kmh for o in observations)

        sources_used = sorted({o.source for o in observations} | {feed_status.source})
        explanation = (
            f"Assessed {len(observations)} coordinate(s) ({live_count} live, {cached_count} cached, "
            f"{len(observations) - live_count - cached_count} fallback). Peak meteorological risk "
            f"{highest_obs.risk_level.value} at {highest_obs.location_name} "
            f"({max_precip} mm precip, {max_wind} km/h wind). "
            f"Public disaster feed: {'connected' if feed_status.connected else 'unavailable/stale'}."
        )
        outputs = {
            "locations_assessed": len(observations),
            "live_observations": live_count,
            "cached_observations": cached_count,
            "highest_risk": highest_obs.risk_level.value,
            "peak_precipitation_mm": max_precip,
            "peak_wind_kmh": max_wind,
            "disaster_feed_connected": feed_status.connected,
            "disaster_feed_events": len(feed_status.items),
        }
        return (
            outputs,
            avg_conf,
            source,
            explanation,
            warnings,
            sources_used,
            (observations, feed_status),
        )
