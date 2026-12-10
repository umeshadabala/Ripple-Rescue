"""Central EmergencyOrchestrator coordinating the 6 specialist agents and optimiser."""

import time
from dataclasses import dataclass
from typing import List, Optional

from backend.app.agents.base import execute_agent_step, utc_now_iso
from backend.app.agents.demand_agent import DemandAssessmentAgent
from backend.app.agents.dispatch_agent import DispatchCoordinationAgent
from backend.app.agents.fleet_agent import FleetManagementAgent
from backend.app.agents.inventory_agent import InventoryIntelligenceAgent
from backend.app.agents.route_agent import RouteIntelligenceAgent
from backend.app.agents.weather_agent import WeatherIntelligenceAgent
from backend.app.core.config import Settings
from backend.app.models.domain import (
    AgentExecutionReport,
    AgentStatus,
    AgentTimelineEvent,
    CommunityDemandAssessment,
    CommunityIncident,
    CriticalAlert,
    DeliveryProposal,
    DemandWeights,
    HazardZone,
    OperationalBriefing,
    OptimisationComparison,
    RouteAssessment,
    SeverityTier,
    Vehicle,
    VehicleStatus,
    Warehouse,
    WeatherObservation,
)
from backend.app.services.gemini_briefing import generate_operational_briefing
from backend.app.services.optimiser import run_optimisation_and_comparison
from backend.app.services.routing_client import RoutingClient
from backend.app.services.weather_client import WeatherClient


@dataclass
class OrchestrationOutput:
    pipeline_duration_ms: float
    weather: List[WeatherObservation]
    demand_assessments: List[CommunityDemandAssessment]
    routes: List[RouteAssessment]
    proposals: List[DeliveryProposal]
    optimisation: OptimisationComparison
    agents: List[AgentExecutionReport]
    timeline: List[AgentTimelineEvent]
    alerts: List[CriticalAlert]
    briefing: OperationalBriefing


class EmergencyOrchestrator:
    """Coordinates intake, 6 specialist agents, deterministic allocation, validation, and briefing."""

    def __init__(
        self,
        settings: Settings,
        weather_client: WeatherClient,
        routing_client: RoutingClient,
    ) -> None:
        self.settings = settings
        self.weather_agent = WeatherIntelligenceAgent(weather_client)
        self.demand_agent = DemandAssessmentAgent()
        self.inventory_agent = InventoryIntelligenceAgent()
        self.fleet_agent = FleetManagementAgent()
        self.route_agent = RouteIntelligenceAgent(routing_client)
        self.dispatch_agent = DispatchCoordinationAgent()

    @staticmethod
    def _validate_constraints(
        proposals: List[DeliveryProposal],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
    ) -> List[str]:
        """Validate hard operational invariants before proposals are exposed."""
        wh_map = {w.id: w for w in warehouses}
        veh_map = {v.id: v for v in vehicles}
        used_vehicles = set()
        wh_draw: dict[str, dict[str, int]] = {
            w.id: {"water_liters": 0, "food_packs": 0, "medical_kits": 0}
            for w in warehouses
        }
        violations: List[str] = []

        for p in proposals:
            if p.vehicle_id in used_vehicles:
                violations.append(f"Duplicate vehicle assignment: {p.vehicle_id}")
            used_vehicles.add(p.vehicle_id)

            veh = veh_map.get(p.vehicle_id)
            if veh is None or veh.status != VehicleStatus.AVAILABLE:
                violations.append(f"Unavailable vehicle assigned: {p.vehicle_id}")
            elif p.payload_weight_kg > veh.capacity_kg + 1e-6:
                violations.append(
                    f"Vehicle {p.vehicle_id} over capacity ({p.payload_weight_kg} > {veh.capacity_kg})"
                )

            if p.intersects_hazard:
                violations.append(f"Proposal {p.id} intersects active road closure")

            wh = wh_map.get(p.source_warehouse_id)
            if wh is None:
                violations.append(f"Unknown warehouse {p.source_warehouse_id}")
            else:
                for field in ("water_liters", "food_packs", "medical_kits"):
                    wh_draw[wh.id][field] += getattr(p.supplies, field)
                    if wh_draw[wh.id][field] > getattr(wh.available_stock, field):
                        violations.append(
                            f"Stock overdraw at {wh.id}.{field}: "
                            f"{wh_draw[wh.id][field]} > {getattr(wh.available_stock, field)}"
                        )
        return violations

    @staticmethod
    def _build_alerts(
        assessments: List[CommunityDemandAssessment],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        hazards: List[HazardZone],
        weather: List[WeatherObservation],
        optimisation: OptimisationComparison,
    ) -> List[CriticalAlert]:
        now = utc_now_iso()
        alerts: List[CriticalAlert] = []

        for hz in hazards:
            if hz.active:
                alerts.append(
                    CriticalAlert(
                        id=f"ALT-HZ-{hz.id}",
                        severity=SeverityTier.CRITICAL,
                        title=f"Road Closure Active: {hz.name}",
                        detail=hz.description,
                        source_agent="Route Intelligence",
                        timestamp=now,
                    )
                )

        for veh in vehicles:
            if veh.status == VehicleStatus.UNAVAILABLE:
                alerts.append(
                    CriticalAlert(
                        id=f"ALT-VEH-{veh.id}",
                        severity=SeverityTier.HIGH,
                        title=f"Vehicle Unavailable: {veh.callsign}",
                        detail=veh.breakdown_reason or "Vehicle offline for maintenance/breakdown.",
                        source_agent="Fleet Management",
                        timestamp=now,
                    )
                )

        for comm in assessments:
            if comm.priority_tier == SeverityTier.CRITICAL:
                alerts.append(
                    CriticalAlert(
                        id=f"ALT-DEM-{comm.community_id}",
                        severity=SeverityTier.CRITICAL,
                        title=f"Critical Need: {comm.community_name}",
                        detail=(
                            f"Priority {comm.priority_score}/100 ({comm.population:,} residents). "
                            f"Net deficit: {comm.net_deficit.water_liters:,}L water, "
                            f"{comm.net_deficit.medical_kits} medical kits."
                        ),
                        source_agent="Demand Assessment",
                        timestamp=now,
                    )
                )

        if optimisation.optimised.fulfilled_demand_pct < 100.0:
            alerts.append(
                CriticalAlert(
                    id="ALT-INV-SHORTAGE",
                    severity=SeverityTier.MODERATE,
                    title="Regional Stock Constraint Detected",
                    detail=(
                        f"Current warehouse inventory covers {optimisation.optimised.fulfilled_demand_pct}% "
                        f"of total weight-normalized demand ({optimisation.optimised.medical_fulfilled_pct}% medical)."
                    ),
                    source_agent="Inventory Intelligence",
                    timestamp=now,
                )
            )

        for w in weather:
            if w.risk_level in (SeverityTier.CRITICAL, SeverityTier.HIGH):
                alerts.append(
                    CriticalAlert(
                        id=f"ALT-WX-{w.location_name[:8].upper().replace(' ', '')}",
                        severity=w.risk_level,
                        title=f"Weather Advisory ({w.risk_level.value}): {w.location_name}",
                        detail=f"{w.weather_summary}, {w.precipitation_mm} mm precip, {w.wind_speed_kmh} km/h wind.",
                        source_agent="Weather Intelligence",
                        timestamp=now,
                    )
                )

        return alerts

    async def run(
        self,
        communities: List[CommunityIncident],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        hazards: List[HazardZone],
        weights: DemandWeights,
        refresh_weather: bool = False,
        existing_proposals: Optional[List[DeliveryProposal]] = None,
    ) -> OrchestrationOutput:
        pipeline_t0 = time.perf_counter()
        reports: List[AgentExecutionReport] = []
        timeline: List[AgentTimelineEvent] = []

        # Stage 1: Incident Intake
        intake_ts = utc_now_iso()
        timeline.append(
            AgentTimelineEvent(
                event_id=f"EVT-STG-01-{int(time.time() * 1000)}",
                timestamp=intake_ts,
                stage="STG-01",
                agent_id="ORCH",
                agent_name="Incident Intake",
                status=AgentStatus.COMPLETED,
                duration_ms=0.5,
                summary=(
                    f"Ingested {len(communities)} community incidents, {len(warehouses)} warehouses, "
                    f"{len(vehicles)} vehicles, and {sum(1 for h in hazards if h.active)} active road closures."
                ),
            )
        )

        # Stage 2: Weather Intelligence
        wx_rep, wx_evt, wx_data = await execute_agent_step(
            self.weather_agent.agent_id,
            self.weather_agent.agent_name,
            self.weather_agent.stage_code,
            self.weather_agent.responsibility,
            {"coordinates_count": len(communities), "force_refresh": refresh_weather},
            self.weather_agent.run(communities, force_refresh=refresh_weather),
        )
        reports.append(wx_rep)
        timeline.append(wx_evt)
        weather_obs: List[WeatherObservation] = wx_data if wx_data is not None else []

        # Stage 3: Demand Assessment
        dem_rep, dem_evt, dem_data = await execute_agent_step(
            self.demand_agent.agent_id,
            self.demand_agent.agent_name,
            self.demand_agent.stage_code,
            self.demand_agent.responsibility,
            {"communities": len(communities), "weights": weights.model_dump()},
            self.demand_agent.run(communities, weights),
        )
        reports.append(dem_rep)
        timeline.append(dem_evt)
        assessments: List[CommunityDemandAssessment] = dem_data if dem_data is not None else []

        # Stage 4: Inventory Intelligence
        inv_rep, inv_evt, _ = await execute_agent_step(
            self.inventory_agent.agent_id,
            self.inventory_agent.agent_name,
            self.inventory_agent.stage_code,
            self.inventory_agent.responsibility,
            {"warehouses": len(warehouses)},
            self.inventory_agent.run(warehouses, assessments),
        )
        reports.append(inv_rep)
        timeline.append(inv_evt)

        # Stage 5: Fleet Management
        flt_rep, flt_evt, _ = await execute_agent_step(
            self.fleet_agent.agent_id,
            self.fleet_agent.agent_name,
            self.fleet_agent.stage_code,
            self.fleet_agent.responsibility,
            {"vehicles": len(vehicles)},
            self.fleet_agent.run(vehicles),
        )
        reports.append(flt_rep)
        timeline.append(flt_evt)

        # Stage 6: Route Intelligence
        rte_rep, rte_evt, rte_data = await execute_agent_step(
            self.route_agent.agent_id,
            self.route_agent.agent_name,
            self.route_agent.stage_code,
            self.route_agent.responsibility,
            {
                "pairs": len(warehouses) * len(communities),
                "active_hazards": [h.id for h in hazards if h.active],
            },
            self.route_agent.run(warehouses, communities, hazards),
        )
        reports.append(rte_rep)
        timeline.append(rte_evt)
        routes: List[RouteAssessment] = rte_data if rte_data is not None else []

        # Stage 7: Deterministic Constrained Allocation & Baseline Comparison
        opt_t0 = time.perf_counter()
        raw_proposals, comparison, opt_warnings = run_optimisation_and_comparison(
            assessments, warehouses, vehicles, routes
        )

        # Ensure non-colliding proposal IDs if human-approved deliveries already exist
        preserved = list(existing_proposals or [])
        existing_ids = {p.id for p in preserved}
        next_num = 1
        for p in raw_proposals:
            while f"PROP-{next_num:03d}" in existing_ids:
                next_num += 1
            p.id = f"PROP-{next_num:03d}"
            existing_ids.add(p.id)
            next_num += 1

        opt_ms = round((time.perf_counter() - opt_t0) * 1000.0, 2)
        timeline.append(
            AgentTimelineEvent(
                event_id=f"EVT-STG-07-{int(time.time() * 1000)}",
                timestamp=utc_now_iso(),
                stage="STG-07",
                agent_id="OPT-01",
                agent_name="Deterministic Optimiser",
                status=AgentStatus.COMPLETED,
                duration_ms=opt_ms,
                summary=(
                    f"Computed {len(raw_proposals)} constrained proposals "
                    f"({comparison.optimised.critical_priority_coverage_pct}% critical coverage vs "
                    f"{comparison.baseline.critical_priority_coverage_pct}% baseline)."
                ),
            )
        )

        # Stage 8: Constraint Validation
        val_t0 = time.perf_counter()
        violations = self._validate_constraints(raw_proposals, warehouses, vehicles)
        if violations:
            opt_warnings.extend(violations)
            raw_proposals = []
        val_ms = round((time.perf_counter() - val_t0) * 1000.0, 2)
        timeline.append(
            AgentTimelineEvent(
                event_id=f"EVT-STG-08-{int(time.time() * 1000)}",
                timestamp=utc_now_iso(),
                stage="STG-08",
                agent_id="VAL-01",
                agent_name="Constraint Validator",
                status=AgentStatus.FAILED if violations else AgentStatus.COMPLETED,
                duration_ms=val_ms,
                summary=(
                    f"Constraint check passed for {len(raw_proposals)} proposals (0 overdraws, 0 overloads)."
                    if not violations
                    else f"Rejected plan due to violations: {'; '.join(violations)}"
                ),
            )
        )

        # Stage 9: Dispatch Coordination Agent
        dsp_rep, dsp_evt, dsp_data = await execute_agent_step(
            self.dispatch_agent.agent_id,
            self.dispatch_agent.agent_name,
            self.dispatch_agent.stage_code,
            self.dispatch_agent.responsibility,
            {"raw_proposals": len(raw_proposals)},
            self.dispatch_agent.run(raw_proposals, comparison, opt_warnings),
        )
        reports.append(dsp_rep)
        timeline.append(dsp_evt)
        staged_proposals: List[DeliveryProposal] = dsp_data if dsp_data is not None else []
        all_proposals = preserved + staged_proposals

        # Stage 10: Consolidated Operational Briefing (optional Gemini + deterministic fallback)
        brf_t0 = time.perf_counter()
        briefing, briefing_warn = await generate_operational_briefing(
            self.settings, assessments, staged_proposals, comparison, weather_obs
        )
        brf_ms = round((time.perf_counter() - brf_t0) * 1000.0, 2)
        timeline.append(
            AgentTimelineEvent(
                event_id=f"EVT-STG-10-{int(time.time() * 1000)}",
                timestamp=utc_now_iso(),
                stage="STG-10",
                agent_id="BRF-01",
                agent_name="Operational Briefing",
                status=AgentStatus.DEGRADED if briefing_warn else AgentStatus.COMPLETED,
                duration_ms=brf_ms,
                summary=(
                    f"Generated consolidated operational briefing via {briefing.source}."
                    + (f" ({briefing_warn})" if briefing_warn else "")
                ),
            )
        )

        alerts = self._build_alerts(
            assessments, warehouses, vehicles, hazards, weather_obs, comparison
        )
        total_ms = round((time.perf_counter() - pipeline_t0) * 1000.0, 2)

        return OrchestrationOutput(
            pipeline_duration_ms=total_ms,
            weather=weather_obs,
            demand_assessments=assessments,
            routes=routes,
            proposals=all_proposals,
            optimisation=comparison,
            agents=reports,
            timeline=timeline,
            alerts=alerts,
            briefing=briefing,
        )
