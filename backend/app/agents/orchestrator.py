"""Central EmergencyOrchestrator coordinating 9 specialist agents concurrently with timeouts and traces."""

import asyncio
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from backend.app.agents.base import execute_agent_step, utc_now_iso
from backend.app.agents.demand_agent import DemandForecastingAgent
from backend.app.agents.dispatch_agent import DispatchCoordinationAgent
from backend.app.agents.emergency_agent import EmergencyAssessmentAgent
from backend.app.agents.fleet_agent import FleetManagementAgent
from backend.app.agents.inventory_agent import InventoryIntelligenceAgent
from backend.app.agents.monitoring_agent import MonitoringVerificationAgent
from backend.app.agents.optimisation_agent import ResourceOptimisationAgent
from backend.app.agents.route_agent import RouteIntelligenceAgent
from backend.app.agents.weather_agent import WeatherIntelligenceAgent
from backend.app.core.config import Settings
from backend.app.gcp.cloud_logging import incident_id_ctx
from backend.app.models.domain import (
    AffectedCommunity,
    AgentExecutionReport,
    AgentStatus,
    AgentTimelineEvent,
    CommunityDemandAssessment,
    CriticalAlert,
    DeliveryProposal,
    DemandWeights,
    DisasterFeedStatus,
    EmergencyIncident,
    HazardZone,
    IncidentExposureAssessment,
    OperationalBriefing,
    OptimisationComparison,
    OrchestrationRunTrace,
    RouteAssessment,
    SeverityTier,
    Vehicle,
    VehicleStatus,
    Warehouse,
    WeatherObservation,
)
from backend.app.providers.base import (
    DisasterFeedProvider,
    RoutingProvider,
    WeatherProvider,
)
from backend.app.services.event_bus import EventBus


@dataclass
class OrchestrationOutput:
    pipeline_duration_ms: float
    weather: List[WeatherObservation]
    disaster_feed: DisasterFeedStatus
    incident_assessments: List[IncidentExposureAssessment]
    demand_assessments: List[CommunityDemandAssessment]
    routes: List[RouteAssessment]
    proposals: List[DeliveryProposal]
    optimisation: OptimisationComparison
    agents: List[AgentExecutionReport]
    timeline: List[AgentTimelineEvent]
    run_trace: OrchestrationRunTrace
    alerts: List[CriticalAlert]
    briefing: OperationalBriefing


class EmergencyOrchestrator:
    """Coordinates 9 specialist agents, retries transient provider failures, and records trace."""

    def __init__(
        self,
        settings: Settings,
        weather_provider: WeatherProvider,
        routing_provider: RoutingProvider,
        disaster_feed_provider: DisasterFeedProvider,
        event_bus: Optional[EventBus] = None,
    ) -> None:
        self.settings = settings
        self.event_bus = event_bus
        self.weather_agent = WeatherIntelligenceAgent(weather_provider, disaster_feed_provider)
        self.emergency_agent = EmergencyAssessmentAgent()
        self.demand_agent = DemandForecastingAgent()
        self.inventory_agent = InventoryIntelligenceAgent()
        self.fleet_agent = FleetManagementAgent()
        self.route_agent = RouteIntelligenceAgent(routing_provider)
        self.optimisation_agent = ResourceOptimisationAgent()
        self.dispatch_agent = DispatchCoordinationAgent()
        self.monitoring_agent = MonitoringVerificationAgent(settings)
        self._idempotency_cache: Dict[str, OrchestrationOutput] = {}

    @staticmethod
    def _build_alerts(
        assessments: List[CommunityDemandAssessment],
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
                        source_agent="Demand Forecasting",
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
                        f"Warehouse inventory covers {optimisation.optimised.fulfilled_demand_pct}% "
                        f"of weight-normalized demand ({optimisation.optimised.medical_fulfilled_pct}% medical)."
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
                        detail=(
                            f"{w.weather_summary}, {w.precipitation_mm} mm precip, "
                            f"{w.wind_speed_kmh} km/h wind ({w.source})."
                        ),
                        source_agent="Weather Intelligence",
                        timestamp=now,
                    )
                )
        return alerts

    async def run(
        self,
        scenario_id: str,
        emergency_incidents: List[EmergencyIncident],
        communities: List[AffectedCommunity],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        hazards: List[HazardZone],
        weights: DemandWeights,
        refresh_weather: bool = False,
        existing_proposals: Optional[List[DeliveryProposal]] = None,
        triggered_by: str = "operator",
        idempotency_key: Optional[str] = None,
    ) -> OrchestrationOutput:
        if idempotency_key and idempotency_key in self._idempotency_cache:
            return self._idempotency_cache[idempotency_key]

        pipeline_t0 = time.perf_counter()
        started_at = utc_now_iso()
        run_id = f"RUN-{int(time.time() * 1000)}"
        reports: List[AgentExecutionReport] = []
        timeline: List[AgentTimelineEvent] = []
        inc_ctx_val = ",".join(inc.id for inc in emergency_incidents[:3]) or scenario_id
        inc_token = incident_id_ctx.set(inc_ctx_val)
        try:
            return await self._execute_pipeline(
                pipeline_t0=pipeline_t0,
                started_at=started_at,
                run_id=run_id,
                scenario_id=scenario_id,
                emergency_incidents=emergency_incidents,
                communities=communities,
                warehouses=warehouses,
                vehicles=vehicles,
                hazards=hazards,
                weights=weights,
                refresh_weather=refresh_weather,
                existing_proposals=existing_proposals,
                triggered_by=triggered_by,
                reports=reports,
                timeline=timeline,
                idempotency_key=idempotency_key,
            )
        finally:
            incident_id_ctx.reset(inc_token)

    async def _execute_pipeline(
        self,
        pipeline_t0: float,
        started_at: str,
        run_id: str,
        scenario_id: str,
        emergency_incidents: List[EmergencyIncident],
        communities: List[AffectedCommunity],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        hazards: List[HazardZone],
        weights: DemandWeights,
        refresh_weather: bool,
        existing_proposals: Optional[List[DeliveryProposal]],
        triggered_by: str,
        reports: List[AgentExecutionReport],
        timeline: List[AgentTimelineEvent],
        idempotency_key: Optional[str],
    ) -> OrchestrationOutput:

        # 1. Weather Intelligence Agent (retries once on transient failure)
        wx_rep, wx_evt, wx_payload = await execute_agent_step(
            self.weather_agent.agent_id,
            self.weather_agent.agent_name,
            self.weather_agent.stage_code,
            self.weather_agent.responsibility,
            {
                "incidents": len(emergency_incidents),
                "communities": len(communities),
                "force_refresh": refresh_weather,
            },
            lambda: self.weather_agent.run(
                emergency_incidents, communities, force_refresh=refresh_weather
            ),
            event_bus=self.event_bus,
            max_retries=1,
        )
        reports.append(wx_rep)
        timeline.append(wx_evt)
        weather_obs: List[WeatherObservation] = wx_payload[0] if wx_payload else []
        disaster_feed: DisasterFeedStatus = (
            wx_payload[1]
            if wx_payload
            else DisasterFeedStatus(
                connected=False,
                source="NASA EONET v3",
                error="Weather agent skipped feed retrieval.",
            )
        )

        # 2. Emergency Assessment Agent
        emg_rep, emg_evt, emg_payload = await execute_agent_step(
            self.emergency_agent.agent_id,
            self.emergency_agent.agent_name,
            self.emergency_agent.stage_code,
            self.emergency_agent.responsibility,
            {
                "incidents": len(emergency_incidents),
                "active_hazards": sum(1 for h in hazards if h.active),
            },
            lambda: self.emergency_agent.run(emergency_incidents, weather_obs, hazards),
            event_bus=self.event_bus,
        )
        reports.append(emg_rep)
        timeline.append(emg_evt)
        inc_assessments: List[IncidentExposureAssessment] = emg_payload or []

        # 3. Demand Forecasting Agent
        dem_rep, dem_evt, dem_payload = await execute_agent_step(
            self.demand_agent.agent_id,
            self.demand_agent.agent_name,
            self.demand_agent.stage_code,
            self.demand_agent.responsibility,
            {"communities": len(communities), "weights": weights.model_dump()},
            lambda: self.demand_agent.run(communities, inc_assessments, weights),
            event_bus=self.event_bus,
        )
        reports.append(dem_rep)
        timeline.append(dem_evt)
        assessments: List[CommunityDemandAssessment] = dem_payload or []

        # 4, 5, 6 run concurrently once demand assessments and weather observations are ready
        (inv_res, flt_res, rte_res) = await asyncio.gather(
            execute_agent_step(
                self.inventory_agent.agent_id,
                self.inventory_agent.agent_name,
                self.inventory_agent.stage_code,
                self.inventory_agent.responsibility,
                {"warehouses": len(warehouses)},
                lambda: self.inventory_agent.run(warehouses, assessments),
                event_bus=self.event_bus,
            ),
            execute_agent_step(
                self.fleet_agent.agent_id,
                self.fleet_agent.agent_name,
                self.fleet_agent.stage_code,
                self.fleet_agent.responsibility,
                {"vehicles": len(vehicles)},
                lambda: self.fleet_agent.run(vehicles),
                event_bus=self.event_bus,
            ),
            execute_agent_step(
                self.route_agent.agent_id,
                self.route_agent.agent_name,
                self.route_agent.stage_code,
                self.route_agent.responsibility,
                {
                    "pairs": len(warehouses) * len(communities),
                    "active_hazards": [h.id for h in hazards if h.active],
                },
                lambda: self.route_agent.run(warehouses, communities, hazards, weather_obs),
                event_bus=self.event_bus,
                max_retries=1,
            ),
        )
        inv_rep, inv_evt, _ = inv_res
        flt_rep, flt_evt, _ = flt_res
        rte_rep, rte_evt, rte_payload = rte_res
        reports.extend([inv_rep, flt_rep, rte_rep])
        timeline.extend([inv_evt, flt_evt, rte_evt])
        routes: List[RouteAssessment] = rte_payload or []

        # 7. Resource Optimisation Agent
        opt_rep, opt_evt, opt_payload = await execute_agent_step(
            self.optimisation_agent.agent_id,
            self.optimisation_agent.agent_name,
            self.optimisation_agent.stage_code,
            self.optimisation_agent.responsibility,
            {"assessments": len(assessments), "routes": len(routes)},
            lambda: self.optimisation_agent.run(assessments, warehouses, vehicles, routes),
            event_bus=self.event_bus,
        )
        reports.append(opt_rep)
        timeline.append(opt_evt)
        raw_proposals: List[DeliveryProposal]
        comparison: OptimisationComparison
        raw_proposals, comparison = opt_payload

        # 8. Dispatch Coordination Agent
        preserved = list(existing_proposals or [])
        dsp_rep, dsp_evt, dsp_payload = await execute_agent_step(
            self.dispatch_agent.agent_id,
            self.dispatch_agent.agent_name,
            self.dispatch_agent.stage_code,
            self.dispatch_agent.responsibility,
            {"raw_proposals": len(raw_proposals), "preserved": len(preserved)},
            lambda: self.dispatch_agent.run(raw_proposals, preserved, comparison),
            event_bus=self.event_bus,
        )
        reports.append(dsp_rep)
        timeline.append(dsp_evt)
        combined_proposals: List[DeliveryProposal] = dsp_payload or preserved

        # 9. Monitoring & Verification Agent
        mon_rep, mon_evt, mon_payload = await execute_agent_step(
            self.monitoring_agent.agent_id,
            self.monitoring_agent.agent_name,
            self.monitoring_agent.stage_code,
            self.monitoring_agent.responsibility,
            {"proposals_to_verify": len(combined_proposals)},
            lambda: self.monitoring_agent.run(
                combined_proposals,
                warehouses,
                vehicles,
                communities,
                assessments,
                comparison,
                weather_obs,
            ),
            event_bus=self.event_bus,
        )
        reports.append(mon_rep)
        timeline.append(mon_evt)
        verified_ok, final_proposals, briefing = mon_payload

        alerts = self._build_alerts(assessments, vehicles, hazards, weather_obs, comparison)
        total_ms = round((time.perf_counter() - pipeline_t0) * 1000.0, 2)
        completed_at = utc_now_iso()

        overall_status = (
            AgentStatus.FAILED
            if any(r.status == AgentStatus.FAILED for r in reports)
            else (
                AgentStatus.DEGRADED
                if any(r.status == AgentStatus.DEGRADED for r in reports)
                else AgentStatus.COMPLETED
            )
        )

        run_trace = OrchestrationRunTrace(
            run_id=run_id,
            scenario_id=scenario_id,
            triggered_by=triggered_by,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=total_ms,
            status=overall_status,
            agents_executed=len(reports),
            proposals_generated=sum(
                1 for p in final_proposals if p.status.value == "PENDING_APPROVAL"
            ),
            verification_passed=verified_ok,
            summary=(
                f"Executed 9 agents in {total_ms} ms; staged "
                f"{sum(1 for p in final_proposals if p.status.value == 'PENDING_APPROVAL')} "
                f"proposal(s) across {len(emergency_incidents)} incident(s)."
            ),
        )

        output = OrchestrationOutput(
            pipeline_duration_ms=total_ms,
            weather=weather_obs,
            disaster_feed=disaster_feed,
            incident_assessments=inc_assessments,
            demand_assessments=assessments,
            routes=routes,
            proposals=final_proposals,
            optimisation=comparison,
            agents=reports,
            timeline=timeline,
            run_trace=run_trace,
            alerts=alerts,
            briefing=briefing,
        )
        if idempotency_key:
            if len(self._idempotency_cache) >= 32:
                self._idempotency_cache.clear()
            self._idempotency_cache[idempotency_key] = output
        return output
