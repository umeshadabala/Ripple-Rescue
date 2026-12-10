"""Agent 6: Route Intelligence integrating OSRM, weather risk, and road-closure avoidance."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    AffectedCommunity,
    HazardZone,
    RouteAssessment,
    SeverityTier,
    Warehouse,
    WeatherObservation,
)
from backend.app.providers.base import RoutingProvider


class RouteIntelligenceAgent:
    agent_id = "AGT-06"
    agent_name = "Route Intelligence"
    stage_code = "STG-06"
    responsibility = (
        "Compute road distances, ETAs, and geometries via OSRM, assess routes against simulated "
        "road closures and destination weather risks, and fall back locally on outage."
    )

    def __init__(self, provider: RoutingProvider) -> None:
        self.provider = provider

    async def run(
        self,
        warehouses: List[Warehouse],
        communities: List[AffectedCommunity],
        hazards: List[HazardZone],
        weather: List[WeatherObservation],
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[str], List[RouteAssessment]]:
        routes: List[RouteAssessment] = []
        warnings: List[str] = []

        wx_by_name = {w.location_name: w.risk_level for w in weather}
        wx_by_inc = {w.incident_id: w.risk_level for w in weather if w.incident_id}

        for wh in warehouses:
            for comm in communities:
                route_id = f"RTE-{wh.id}-{comm.id}"
                comm_wx_risk = wx_by_name.get(
                    comm.name, wx_by_inc.get(comm.incident_id, SeverityTier.LOW)
                )
                assessment, warn = await self.provider.assess_route(
                    route_id=route_id,
                    origin_id=wh.id,
                    origin_name=wh.name,
                    origin=wh.coordinates,
                    destination_id=comm.id,
                    destination_name=comm.name,
                    destination=comm.coordinates,
                    hazards=hazards,
                    weather_risk=comm_wx_risk,
                )
                routes.append(assessment)
                if warn:
                    warnings.append(warn)

        osrm_count = sum(1 for r in routes if r.source in ("osrm-public-demo", "osrm-cached"))
        detour_count = sum(1 for r in routes if r.detour_applied)
        blocked_count = sum(1 for r in routes if r.intersects_hazard)
        avg_conf = round(sum(r.confidence for r in routes) / max(1, len(routes)), 2)

        source = (
            "osrm-public-demo"
            if osrm_count == len(routes)
            else ("mixed-osrm-fallback" if osrm_count > 0 else "deterministic-local-fallback")
        )
        sources_used: List[str] = sorted({str(r.source) for r in routes}) or ["none"]
        explanation = (
            f"Evaluated {len(routes)} corridor(s) against {sum(1 for h in hazards if h.active)} "
            f"active closure(s): {osrm_count} via OSRM, {len(routes) - osrm_count} local fallback, "
            f"{detour_count} bypass detour(s), {blocked_count} obstructed. Estimated routes only."
        )
        outputs = {
            "corridors_evaluated": len(routes),
            "osrm_routes": osrm_count,
            "fallback_routes": len(routes) - osrm_count,
            "detours_applied": detour_count,
            "obstructed_routes": blocked_count,
        }
        return (
            outputs,
            avg_conf,
            source,
            explanation,
            warnings,
            sources_used,
            routes,
        )
