"""Agent 5: Route Intelligence integrating OSRM with hazard checks and deterministic fallback."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    CommunityIncident,
    HazardZone,
    RouteAssessment,
    Warehouse,
)
from backend.app.services.routing_client import RoutingClient


class RouteIntelligenceAgent:
    agent_id = "AGT-05"
    agent_name = "Route Intelligence"
    stage_code = "STG-06"
    responsibility = (
        "Compute road distance, duration, and GeoJSON geometries via OSRM (lon,lat ordering), "
        "assess corridors against active simulated road closures, and fall back locally on outage."
    )

    def __init__(self, client: RoutingClient) -> None:
        self.client = client

    async def run(
        self,
        warehouses: List[Warehouse],
        communities: List[CommunityIncident],
        hazards: List[HazardZone],
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[RouteAssessment]]:
        routes: List[RouteAssessment] = []
        warnings: List[str] = []

        # Sequential to strictly respect >= 1.05s interval on public OSRM demo
        idx = 1
        for wh in warehouses:
            for comm in communities:
                route_id = f"RTE-{wh.id}-{comm.id}"
                assessment, warn = await self.client.assess_route(
                    route_id=route_id,
                    origin_id=wh.id,
                    origin_name=wh.name,
                    origin=wh.coordinates,
                    destination_id=comm.id,
                    destination_name=comm.name,
                    destination=comm.coordinates,
                    hazards=hazards,
                )
                routes.append(assessment)
                if warn:
                    warnings.append(warn)
                idx += 1

        osrm_count = sum(1 for r in routes if r.source == "osrm-public-demo")
        detour_count = sum(1 for r in routes if r.detour_applied)
        blocked_count = sum(1 for r in routes if r.intersects_hazard)
        avg_conf = round(sum(r.confidence for r in routes) / max(1, len(routes)), 2)

        source = (
            "osrm-public-demo"
            if osrm_count == len(routes)
            else ("mixed-osrm-fallback" if osrm_count > 0 else "deterministic-local-fallback")
        )
        explanation = (
            f"Evaluated {len(routes)} warehouse-to-community corridors against "
            f"{sum(1 for h in hazards if h.active)} active closure(s): "
            f"{osrm_count} via OSRM, {len(routes) - osrm_count} local fallback, "
            f"{detour_count} bypass detour(s), {blocked_count} obstructed. Advisory only."
        )
        outputs = {
            "corridors_evaluated": len(routes),
            "osrm_routes": osrm_count,
            "fallback_routes": len(routes) - osrm_count,
            "detours_applied": detour_count,
            "obstructed_routes": blocked_count,
        }
        return outputs, avg_conf, source, explanation, warnings, routes
