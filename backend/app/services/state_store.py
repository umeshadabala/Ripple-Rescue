"""Persistent, async-lock-guarded multi-location state store with WebSocket event broadcasting."""

import asyncio
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status

from backend.app.agents.orchestrator import EmergencyOrchestrator
from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.db.database import DatabaseRepository, PersistedSnapshot
from backend.app.db.repository import PersistenceRepository
from backend.app.gcp.cloud_logging import log_structured
from backend.app.gcp.firestore_repo import FirestoreRepository
from backend.app.gcp.pubsub_service import CloudPubSubService
from backend.app.models.api import (
    AgentsResponse,
    AuditLogsPageResponse,
    CreateCommunityRequest,
    CreateIncidentRequest,
    CreateVehicleRequest,
    CreateWarehouseRequest,
    DashboardKPIs,
    DashboardResponse,
    DeliveriesResponse,
    EventsHistoryResponse,
    FleetResponse,
    GeocodeSearchResponse,
    IncidentsResponse,
    InventoryResponse,
    RoutesResponse,
    ScenarioUpdateRequest,
    UpdateIncidentRequest,
    UpdateWarehouseStockRequest,
    WeatherResponse,
)
from backend.app.models.domain import (
    VALID_DELIVERY_TRANSITIONS,
    AffectedCommunity,
    AgentExecutionReport,
    AgentTimelineEvent,
    AuditLogEntry,
    CommunityDemandAssessment,
    Coordinates,
    CriticalAlert,
    DeliveryMilestone,
    DeliveryProposal,
    DeliveryStatus,
    DemandWeights,
    DisasterFeedStatus,
    EmergencyIncident,
    HazardZone,
    IncidentExposureAssessment,
    OperationalBriefing,
    OptimisationComparison,
    OrchestrationRunTrace,
    RouteAssessment,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
    WeatherObservation,
)
from backend.app.providers.base import (
    DisasterFeedProvider,
    GeocodingProvider,
    RoutingProvider,
    WeatherProvider,
)
from backend.app.providers.disaster_feed_provider import NasaEonetFeedProvider
from backend.app.providers.geocoding_provider import CompositeGeocodingProvider
from backend.app.providers.routing_provider import OSRMRoutingProvider
from backend.app.providers.weather_provider import OpenMeteoWeatherProvider
from backend.app.services.event_bus import EventBus
from backend.app.services.scenario_data import build_scenario, list_scenarios

logger = get_logger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _select_repository(settings: Settings) -> PersistenceRepository:
    """Choose Firestore when configured/reachable or fall back to SQLAlchemy DB."""
    if settings.persistence_backend == "firestore" or (
        settings.persistence_backend == "auto" and bool((settings.gcp_project_id or "").strip())
    ):
        try:
            repo = FirestoreRepository(
                project_id=settings.gcp_project_id,
                database_id=settings.firestore_database,
            )
            return repo
        except Exception as exc:
            log_structured(
                logger,
                20,
                "Firestore initialization unavailable; falling back to SQLAlchemy repository",
                error=type(exc).__name__,
            )
    return DatabaseRepository(settings.database_url)


class SimulationStateStore:
    """Thread/async-safe operational store backed by PersistenceRepository + EventBus/PubSub."""

    def __init__(
        self,
        settings: Settings,
        db: Optional[PersistenceRepository] = None,
        weather_provider: Optional[WeatherProvider] = None,
        geocoding_provider: Optional[GeocodingProvider] = None,
        routing_provider: Optional[RoutingProvider] = None,
        disaster_feed_provider: Optional[DisasterFeedProvider] = None,
        event_bus: Optional[EventBus] = None,
        pubsub_service: Optional[CloudPubSubService] = None,
    ) -> None:
        self.settings = settings
        self.db: PersistenceRepository = db or _select_repository(settings)
        self.pubsub_service = pubsub_service or CloudPubSubService(settings)
        self.event_bus = event_bus or EventBus(external_sink=self.pubsub_service.publish_event)
        self.weather_provider = weather_provider or OpenMeteoWeatherProvider(settings)
        self.geocoding_provider = geocoding_provider or CompositeGeocodingProvider(settings)
        self.routing_provider = routing_provider or OSRMRoutingProvider(settings)
        self.disaster_feed_provider = disaster_feed_provider or NasaEonetFeedProvider(settings)
        self.orchestrator = EmergencyOrchestrator(
            settings=settings,
            weather_provider=self.weather_provider,
            routing_provider=self.routing_provider,
            disaster_feed_provider=self.disaster_feed_provider,
            event_bus=self.event_bus,
        )
        self._lock = asyncio.Lock()
        self._initialized = False
        self._load_seed_fields("vijayawada-flood")

    def _load_seed_fields(self, scenario_id: str) -> None:
        seed = build_scenario(scenario_id)
        self.active_scenario_id: str = scenario_id
        self.simulation_tick: int = 0
        self.last_run_at: str = _now_iso()
        self.pipeline_duration_ms: float = 0.0
        self.weights: DemandWeights = DemandWeights()
        self.emergency_incidents: List[EmergencyIncident] = seed.emergency_incidents
        self.communities: List[AffectedCommunity] = seed.communities
        self.warehouses: List[Warehouse] = seed.warehouses
        self.vehicles: List[Vehicle] = seed.vehicles
        self.hazards: List[HazardZone] = seed.hazards
        self.weather: List[WeatherObservation] = []
        self.disaster_feed: DisasterFeedStatus = DisasterFeedStatus(
            connected=False, source="NASA EONET v3"
        )
        self.incident_assessments: List[IncidentExposureAssessment] = []
        self.demand_assessments: List[CommunityDemandAssessment] = []
        self.routes: List[RouteAssessment] = []
        self.deliveries: List[DeliveryProposal] = []
        self.optimisation: Optional[OptimisationComparison] = None
        self.agents: List[AgentExecutionReport] = []
        self.timeline: List[AgentTimelineEvent] = []
        self.run_history: List[OrchestrationRunTrace] = []
        self.alerts: List[CriticalAlert] = []
        self.briefing: Optional[OperationalBriefing] = None
        self.audit_log: List[AuditLogEntry] = []

    def _append_audit(
        self, actor: str, action: str, entity_type: str, entity_id: str, detail: str
    ) -> None:
        entry = AuditLogEntry(
            id=f"AUD-{len(self.audit_log) + 1:05d}-{int(datetime.now(timezone.utc).timestamp() * 1000) % 10000}",
            timestamp=_now_iso(),
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail=detail,
        )
        self.audit_log.append(entry)
        if len(self.audit_log) > 150:
            self.audit_log = self.audit_log[-150:]

    def _persist_locked(self) -> None:
        snapshot = PersistedSnapshot(
            active_scenario_id=self.active_scenario_id,
            simulation_tick=self.simulation_tick,
            last_run_at=self.last_run_at,
            pipeline_duration_ms=self.pipeline_duration_ms,
            weights=self.weights,
            emergency_incidents=self.emergency_incidents,
            communities=self.communities,
            warehouses=self.warehouses,
            vehicles=self.vehicles,
            hazards=self.hazards,
            deliveries=self.deliveries,
            run_history=self.run_history,
            audit_log=self.audit_log,
        )
        self.db.save_snapshot(snapshot)

    async def ensure_initialized(self) -> None:
        """Load persisted DB snapshot or seed & run initial orchestration."""
        if self._initialized:
            return
        async with self._lock:
            if self._initialized:
                return
            saved = self.db.load_snapshot()
            if saved is not None and (saved.emergency_incidents or saved.communities):
                self.active_scenario_id = saved.active_scenario_id
                self.simulation_tick = saved.simulation_tick
                self.last_run_at = saved.last_run_at
                self.pipeline_duration_ms = saved.pipeline_duration_ms
                self.weights = saved.weights
                self.emergency_incidents = saved.emergency_incidents
                self.communities = saved.communities
                self.warehouses = saved.warehouses
                self.vehicles = saved.vehicles
                self.hazards = saved.hazards
                self.deliveries = saved.deliveries
                self.run_history = saved.run_history
                self.audit_log = saved.audit_log
                await self._run_orchestrator_locked(
                    refresh_weather=False, triggered_by="startup-hydrate"
                )
            else:
                self._append_audit(
                    "system",
                    "scenario.seeded",
                    "scenario",
                    self.active_scenario_id,
                    f"Seeded initial scenario '{self.active_scenario_id}'.",
                )
                await self._run_orchestrator_locked(
                    refresh_weather=False, triggered_by="startup-seed"
                )
            self._initialized = True

    async def _run_orchestrator_locked(
        self, refresh_weather: bool = False, triggered_by: str = "operator"
    ) -> None:
        preserved = [d for d in self.deliveries if d.status != DeliveryStatus.PENDING_APPROVAL]
        output = await self.orchestrator.run(
            scenario_id=self.active_scenario_id,
            emergency_incidents=self.emergency_incidents,
            communities=self.communities,
            warehouses=self.warehouses,
            vehicles=self.vehicles,
            hazards=self.hazards,
            weights=self.weights,
            refresh_weather=refresh_weather,
            existing_proposals=preserved,
            triggered_by=triggered_by,
        )
        self.simulation_tick += 1
        self.last_run_at = _now_iso()
        self.pipeline_duration_ms = output.pipeline_duration_ms
        self.weather = output.weather
        self.disaster_feed = output.disaster_feed
        self.incident_assessments = output.incident_assessments
        self.demand_assessments = output.demand_assessments
        self.routes = output.routes
        self.deliveries = output.proposals
        self.optimisation = output.optimisation
        self.agents = output.agents
        self.timeline = output.timeline
        self.run_history.append(output.run_trace)
        if len(self.run_history) > 30:
            self.run_history = self.run_history[-30:]
        self.alerts = output.alerts
        self.briefing = output.briefing
        self._persist_locked()

        await self.event_bus.publish(
            "orchestration.completed",
            {
                "scenario_id": self.active_scenario_id,
                "tick": self.simulation_tick,
                "duration_ms": self.pipeline_duration_ms,
                "proposals_count": len(self.deliveries),
                "triggered_by": triggered_by,
            },
        )

    async def _ensure_unlocked(self) -> None:
        if not self._initialized:
            saved = self.db.load_snapshot()
            if saved is not None and (saved.emergency_incidents or saved.communities):
                self.active_scenario_id = saved.active_scenario_id
                self.emergency_incidents = saved.emergency_incidents
                self.communities = saved.communities
                self.warehouses = saved.warehouses
                self.vehicles = saved.vehicles
                self.hazards = saved.hazards
                self.deliveries = saved.deliveries
                self.run_history = saved.run_history
                self.audit_log = saved.audit_log
            await self._run_orchestrator_locked(refresh_weather=False, triggered_by="lazy-init")
            self._initialized = True

    async def search_locations(self, query: str, limit: int = 5) -> GeocodeSearchResponse:
        results, err = await self.geocoding_provider.search(query, limit=limit)
        return GeocodeSearchResponse(query=query, results=results, error=err)

    async def run_simulation(
        self,
        weights: Optional[DemandWeights] = None,
        refresh_weather: bool = False,
        triggered_by: str = "operator",
    ) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            if weights is not None:
                self.weights = weights
            self._append_audit(
                triggered_by,
                "orchestrator.run",
                "scenario",
                self.active_scenario_id,
                f"Executed 9-agent orchestrator (refresh_weather={refresh_weather}).",
            )
            await self._run_orchestrator_locked(
                refresh_weather=refresh_weather, triggered_by=triggered_by
            )
            return self._build_dashboard_locked()

    async def switch_scenario(self, scenario_id: str) -> DashboardResponse:
        async with self._lock:
            try:
                build_scenario(scenario_id)
            except KeyError as exc:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Unknown scenario '{scenario_id}'.",
                ) from exc
            self.weather_provider.clear_cache()
            self.routing_provider.clear_cache()
            self._load_seed_fields(scenario_id)
            self._append_audit(
                "operator",
                "scenario.switched",
                "scenario",
                scenario_id,
                f"Switched operational region to scenario '{scenario_id}'.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="scenario-switch"
            )
            self._initialized = True
            await self.event_bus.publish(
                "scenario.switched",
                {"scenario_id": scenario_id, "tick": self.simulation_tick},
            )
            return self._build_dashboard_locked()

    async def reset_scenario(self) -> DashboardResponse:
        async with self._lock:
            target = self.active_scenario_id
            self.weather_provider.clear_cache()
            self.routing_provider.clear_cache()
            self._load_seed_fields(target)
            self._append_audit(
                "operator",
                "scenario.reset",
                "scenario",
                target,
                f"Reset scenario '{target}' to baseline seed state.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="scenario-reset"
            )
            self._initialized = True
            await self.event_bus.publish(
                "scenario.reset",
                {"scenario_id": target, "tick": self.simulation_tick},
            )
            return self._build_dashboard_locked()

    async def create_incident(self, req: CreateIncidentRequest) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            inc_id = f"INC-{len(self.emergency_incidents) + 1:03d}"
            incident = EmergencyIncident(
                id=inc_id,
                title=req.title.strip(),
                incident_type=req.incident_type.strip(),
                location_name=req.location_name.strip(),
                region=req.region.strip() or req.location_name.strip(),
                country=req.country.strip() or "Custom Location",
                coordinates=req.coordinates,
                severity_score=req.severity_score,
                affected_population=req.affected_population,
                notes=req.notes.strip(),
                is_simulated=True,
                data_source="manual-entry",
            )
            self.emergency_incidents.append(incident)

            if req.create_initial_community:
                comm_id = f"COMM-{len(self.communities) + 1:03d}"
                self.communities.append(
                    AffectedCommunity(
                        id=comm_id,
                        incident_id=inc_id,
                        name=f"{req.location_name.strip()} Impact Sector",
                        district=req.region.strip() or req.country.strip() or "Custom",
                        coordinates=req.coordinates,
                        population=req.affected_population,
                        severity_score=req.severity_score,
                        vulnerability_index=req.vulnerability_index,
                        available_supplies=req.initial_supplies or SupplyBundle(),
                        notes=req.notes.strip() or "Operator-created impact community.",
                        is_simulated=True,
                        data_source="manual-entry",
                    )
                )

            self._append_audit(
                "operator",
                "incident.created",
                "incident",
                inc_id,
                f"Created incident '{incident.title}' at {incident.location_name} ({incident.coordinates.lat:.4f}, {incident.coordinates.lon:.4f}).",
            )
            await self._run_orchestrator_locked(
                refresh_weather=True, triggered_by="incident-create"
            )
            await self.event_bus.publish(
                "incident.created",
                {
                    "incident_id": inc_id,
                    "title": incident.title,
                    "location_name": incident.location_name,
                    "severity_score": incident.severity_score,
                },
            )
            return self._build_dashboard_locked()

    async def update_incident(
        self, incident_id: str, req: UpdateIncidentRequest
    ) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            inc = next((i for i in self.emergency_incidents if i.id == incident_id), None)
            if inc is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Incident '{incident_id}' not found.",
                )
            if req.severity_score is not None:
                inc.severity_score = req.severity_score
            if req.affected_population is not None:
                inc.affected_population = req.affected_population
            if req.status is not None:
                inc.status = req.status
            if req.notes is not None:
                inc.notes = req.notes

            self._append_audit(
                "operator",
                "incident.updated",
                "incident",
                incident_id,
                f"Updated incident '{incident_id}' (severity={inc.severity_score}, status={inc.status.value}).",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="incident-update"
            )
            await self.event_bus.publish(
                "incident.updated",
                {
                    "incident_id": incident_id,
                    "severity_score": inc.severity_score,
                    "status": inc.status.value,
                },
            )
            return self._build_dashboard_locked()

    async def create_community(self, req: CreateCommunityRequest) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            if not any(i.id == req.incident_id for i in self.emergency_incidents):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Referenced incident '{req.incident_id}' not found.",
                )
            comm_id = f"COMM-{len(self.communities) + 1:03d}"
            comm = AffectedCommunity(
                id=comm_id,
                incident_id=req.incident_id,
                name=req.name.strip(),
                district=req.district.strip() or "Custom District",
                coordinates=req.coordinates,
                population=req.population,
                severity_score=req.severity_score,
                vulnerability_index=req.vulnerability_index,
                available_supplies=req.available_supplies,
                notes=req.notes.strip(),
                is_simulated=True,
                data_source="manual-entry",
            )
            self.communities.append(comm)
            self._append_audit(
                "operator",
                "community.created",
                "community",
                comm_id,
                f"Added affected community '{comm.name}' (pop {comm.population:,}) under {req.incident_id}.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=True, triggered_by="community-create"
            )
            await self.event_bus.publish(
                "incident.updated",
                {"community_id": comm_id, "incident_id": req.incident_id},
            )
            return self._build_dashboard_locked()

    async def create_warehouse(self, req: CreateWarehouseRequest) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            wh_id = f"WH-{len(self.warehouses) + 1:03d}"
            wh = Warehouse(
                id=wh_id,
                name=req.name.strip(),
                region=req.region.strip() or "Custom Region",
                country=req.country.strip() or "Custom",
                coordinates=req.coordinates,
                initial_stock=req.initial_stock.model_copy(deep=True),
                available_stock=req.initial_stock.model_copy(deep=True),
                is_simulated=True,
                data_source="manual-entry",
            )
            self.warehouses.append(wh)
            self._append_audit(
                "operator",
                "warehouse.created",
                "warehouse",
                wh_id,
                f"Added warehouse '{wh.name}' at {wh.coordinates.lat:.4f}, {wh.coordinates.lon:.4f}.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="warehouse-create"
            )
            await self.event_bus.publish(
                "inventory.updated",
                {"warehouse_id": wh_id, "action": "created"},
            )
            return self._build_dashboard_locked()

    async def update_warehouse_stock(
        self, warehouse_id: str, req: UpdateWarehouseStockRequest
    ) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            wh = next((w for w in self.warehouses if w.id == warehouse_id), None)
            if wh is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Warehouse '{warehouse_id}' not found.",
                )
            wh.available_stock = SupplyBundle(
                water_liters=req.water_liters,
                food_packs=req.food_packs,
                medical_kits=req.medical_kits,
            )
            self._append_audit(
                "operator",
                "inventory.updated",
                "warehouse",
                warehouse_id,
                f"Updated available stock at {warehouse_id}: {req.water_liters}L water, {req.food_packs} food, {req.medical_kits} med.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="inventory-update"
            )
            await self.event_bus.publish(
                "inventory.updated",
                {
                    "warehouse_id": warehouse_id,
                    "available_stock": wh.available_stock.model_dump(),
                },
            )
            return self._build_dashboard_locked()

    async def create_vehicle(self, req: CreateVehicleRequest) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            wh = next((w for w in self.warehouses if w.id == req.home_warehouse_id), None)
            if wh is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Home warehouse '{req.home_warehouse_id}' not found.",
                )
            veh_id = f"VEH-{len(self.vehicles) + 1:03d}"
            veh = Vehicle(
                id=veh_id,
                callsign=req.callsign.strip(),
                vehicle_type=req.vehicle_type.strip(),
                driver_name=req.driver_name.strip(),
                home_warehouse_id=wh.id,
                coordinates=Coordinates(lat=wh.coordinates.lat, lon=wh.coordinates.lon),
                capacity_kg=req.capacity_kg,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
                tracking_mode="depot-standby",
            )
            self.vehicles.append(veh)
            self._append_audit(
                "operator",
                "fleet.vehicle_registered",
                "vehicle",
                veh_id,
                f"Registered vehicle '{veh.callsign}' ({veh.capacity_kg:.0f} kg) at {wh.id}.",
            )
            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by="vehicle-create"
            )
            await self.event_bus.publish(
                "fleet.updated",
                {"vehicle_id": veh_id, "action": "registered"},
            )
            return self._build_dashboard_locked()

    async def apply_scenario_update(self, req: ScenarioUpdateRequest) -> DashboardResponse:
        async with self._lock:
            await self._ensure_unlocked()
            if req.action == "toggle_road_closure":
                hz = next((h for h in self.hazards if h.id == req.target_id), None)
                if hz is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Hazard zone '{req.target_id}' not found.",
                    )
                hz.active = (not hz.active) if req.active is None else req.active
                self._append_audit(
                    "operator",
                    "hazard.toggled",
                    "hazard",
                    hz.id,
                    f"Set road closure '{hz.name}' active={hz.active}.",
                )

            elif req.action == "add_road_closure":
                if req.coordinates is None or not req.name:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="add_road_closure requires 'name' and 'coordinates'.",
                    )
                new_id = f"HZ-{len(self.hazards) + 1:02d}"
                self.hazards.append(
                    HazardZone(
                        id=new_id,
                        name=req.name[:80],
                        hazard_type="road_closure",
                        coordinates=req.coordinates,
                        radius_km=req.radius_km or 1.2,
                        active=True,
                        description=req.reason
                        or "Operator-simulated road closure during response.",
                        is_simulated=True,
                        data_source="manual-entry",
                    )
                )
                self._append_audit(
                    "operator",
                    "hazard.added",
                    "hazard",
                    new_id,
                    f"Added road closure '{req.name}' ({req.radius_km or 1.2} km).",
                )

            elif req.action == "toggle_vehicle_breakdown":
                veh = next((v for v in self.vehicles if v.id == req.target_id), None)
                if veh is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Vehicle '{req.target_id}' not found.",
                    )
                if veh.status == VehicleStatus.UNAVAILABLE:
                    veh.status = VehicleStatus.AVAILABLE
                    veh.breakdown_reason = None
                    self._append_audit(
                        "operator",
                        "fleet.restored",
                        "vehicle",
                        veh.id,
                        f"Restored vehicle '{veh.callsign}' to AVAILABLE pool.",
                    )
                else:
                    if veh.assigned_delivery_id:
                        linked = next(
                            (d for d in self.deliveries if d.id == veh.assigned_delivery_id),
                            None,
                        )
                        if linked and linked.status == DeliveryStatus.APPROVED:
                            wh = next(
                                (w for w in self.warehouses if w.id == linked.source_warehouse_id),
                                None,
                            )
                            if wh:
                                for field in ("water_liters", "food_packs", "medical_kits"):
                                    qty = getattr(linked.supplies, field)
                                    setattr(
                                        wh.reserved_stock,
                                        field,
                                        max(0, getattr(wh.reserved_stock, field) - qty),
                                    )
                                    setattr(
                                        wh.available_stock,
                                        field,
                                        getattr(wh.available_stock, field) + qty,
                                    )
                            self.deliveries = [d for d in self.deliveries if d.id != linked.id]
                        elif linked and linked.status in (
                            DeliveryStatus.DISPATCHED,
                            DeliveryStatus.IN_TRANSIT,
                        ):
                            raise HTTPException(
                                status_code=status.HTTP_409_CONFLICT,
                                detail=f"Vehicle {veh.id} is currently {linked.status.value}; resolve delivery before taking offline.",
                            )
                    veh.status = VehicleStatus.UNAVAILABLE
                    veh.assigned_delivery_id = None
                    veh.breakdown_reason = (
                        req.reason or "Simulated mechanical breakdown / axle failure"
                    )
                    self._append_audit(
                        "operator",
                        "fleet.breakdown",
                        "vehicle",
                        veh.id,
                        f"Marked vehicle '{veh.callsign}' UNAVAILABLE: {veh.breakdown_reason}.",
                    )

            elif req.action == "update_weights":
                if req.weights is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="update_weights requires 'weights' payload.",
                    )
                self.weights = req.weights
                self._append_audit(
                    "operator",
                    "demand.weights_updated",
                    "weights",
                    "global",
                    f"Updated priority scoring weights: {req.weights.model_dump()}.",
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported scenario action '{req.action}'.",
                )

            await self._run_orchestrator_locked(
                refresh_weather=False, triggered_by=f"scenario:{req.action}"
            )
            await self.event_bus.publish(
                "routes.recalculated",
                {"action": req.action, "target_id": req.target_id},
            )
            return self._build_dashboard_locked()

    async def approve_delivery(
        self, delivery_id: str, actor: str = "dispatcher", note: Optional[str] = None
    ) -> DeliveryProposal:
        async with self._lock:
            await self._ensure_unlocked()
            prop = next((d for d in self.deliveries if d.id == delivery_id), None)
            if prop is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Delivery proposal '{delivery_id}' not found.",
                )
            if prop.status != DeliveryStatus.PENDING_APPROVAL:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Delivery '{delivery_id}' cannot be approved because its status is "
                        f"already '{prop.status.value}'."
                    ),
                )

            wh = next((w for w in self.warehouses if w.id == prop.source_warehouse_id), None)
            veh = next((v for v in self.vehicles if v.id == prop.vehicle_id), None)
            if wh is None or veh is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Referenced warehouse or vehicle no longer exists.",
                )
            if veh.status != VehicleStatus.AVAILABLE:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Vehicle '{veh.id}' is not available (status: {veh.status.value}).",
                )

            for field in ("water_liters", "food_packs", "medical_kits"):
                needed = getattr(prop.supplies, field)
                avail = getattr(wh.available_stock, field)
                if needed > avail:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Insufficient stock at {wh.id} for {field}: "
                            f"needed {needed}, available {avail}."
                        ),
                    )

            for field in ("water_liters", "food_packs", "medical_kits"):
                needed = getattr(prop.supplies, field)
                setattr(wh.available_stock, field, getattr(wh.available_stock, field) - needed)
                setattr(wh.reserved_stock, field, getattr(wh.reserved_stock, field) + needed)

            veh.status = VehicleStatus.ASSIGNED
            veh.assigned_delivery_id = prop.id
            now = _now_iso()
            prop.status = DeliveryStatus.APPROVED
            prop.updated_at = now
            prop.milestones.append(
                DeliveryMilestone(
                    status=DeliveryStatus.APPROVED,
                    timestamp=now,
                    note=note
                    or "Human operator approved proposal; stock reserved & vehicle assigned.",
                    actor=actor,
                )
            )
            self._append_audit(
                actor,
                "delivery.approved",
                "delivery",
                prop.id,
                f"Approved {prop.id} ({prop.source_warehouse_id} -> {prop.destination_community_id}, vehicle {prop.vehicle_id}).",
            )
            self._persist_locked()
            if isinstance(self.db, FirestoreRepository):
                self.db.atomic_reserve_delivery(
                    delivery_id=prop.id,
                    warehouse_id=wh.id,
                    vehicle_id=veh.id,
                    updated_delivery=prop,
                    updated_warehouse=wh,
                    updated_vehicle=veh,
                )
            await self.event_bus.publish(
                "delivery.approved",
                {"delivery_id": prop.id, "vehicle_id": veh.id, "warehouse_id": wh.id},
            )
            return prop.model_copy(deep=True)

    async def reject_delivery(
        self, delivery_id: str, actor: str = "dispatcher", reason: Optional[str] = None
    ) -> DeliveryProposal:
        async with self._lock:
            await self._ensure_unlocked()
            prop = next((d for d in self.deliveries if d.id == delivery_id), None)
            if prop is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Delivery proposal '{delivery_id}' not found.",
                )
            if prop.status != DeliveryStatus.PENDING_APPROVAL:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Delivery '{delivery_id}' cannot be rejected from status '{prop.status.value}'."
                    ),
                )
            now = _now_iso()
            prop.status = DeliveryStatus.REJECTED
            prop.rejection_reason = reason or "Rejected by human dispatcher."
            prop.updated_at = now
            prop.milestones.append(
                DeliveryMilestone(
                    status=DeliveryStatus.REJECTED,
                    timestamp=now,
                    note=prop.rejection_reason,
                    actor=actor,
                )
            )
            self._append_audit(
                actor,
                "delivery.rejected",
                "delivery",
                prop.id,
                f"Rejected {prop.id}: {prop.rejection_reason}",
            )
            self._persist_locked()
            await self.event_bus.publish(
                "delivery.rejected",
                {"delivery_id": prop.id, "reason": prop.rejection_reason},
            )
            return prop.model_copy(deep=True)

    async def update_delivery_status(
        self,
        delivery_id: str,
        target_status: DeliveryStatus,
        actor: str = "dispatcher",
        note: Optional[str] = None,
    ) -> DeliveryProposal:
        async with self._lock:
            await self._ensure_unlocked()
            prop = next((d for d in self.deliveries if d.id == delivery_id), None)
            if prop is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Delivery proposal '{delivery_id}' not found.",
                )

            allowed = VALID_DELIVERY_TRANSITIONS.get(prop.status, [])
            if target_status not in allowed:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Invalid status transition from '{prop.status.value}' to "
                        f"'{target_status.value}'. Allowed: {[s.value for s in allowed]}."
                    ),
                )

            wh = next((w for w in self.warehouses if w.id == prop.source_warehouse_id), None)
            veh = next((v for v in self.vehicles if v.id == prop.vehicle_id), None)
            comm = next(
                (c for c in self.communities if c.id == prop.destination_community_id),
                None,
            )

            if target_status == DeliveryStatus.DISPATCHED:
                if wh:
                    for field in ("water_liters", "food_packs", "medical_kits"):
                        qty = getattr(prop.supplies, field)
                        setattr(
                            wh.reserved_stock,
                            field,
                            max(0, getattr(wh.reserved_stock, field) - qty),
                        )
                        setattr(
                            wh.dispatched_stock,
                            field,
                            getattr(wh.dispatched_stock, field) + qty,
                        )
                if veh:
                    veh.status = VehicleStatus.EN_ROUTE

            elif target_status == DeliveryStatus.IN_TRANSIT:
                if veh and comm:
                    veh.status = VehicleStatus.EN_ROUTE
                    if veh.is_simulated:
                        veh.tracking_mode = "simulated-position"
                        veh.coordinates = Coordinates(
                            lat=round((veh.coordinates.lat + comm.coordinates.lat) / 2.0, 5),
                            lon=round((veh.coordinates.lon + comm.coordinates.lon) / 2.0, 5),
                        )

            elif target_status == DeliveryStatus.DELIVERED:
                if comm:
                    for field in ("water_liters", "food_packs", "medical_kits"):
                        qty = getattr(prop.supplies, field)
                        setattr(
                            comm.available_supplies,
                            field,
                            getattr(comm.available_supplies, field) + qty,
                        )
                if veh and wh:
                    veh.status = VehicleStatus.AVAILABLE
                    veh.assigned_delivery_id = None
                    veh.tracking_mode = "depot-standby"
                    veh.coordinates = Coordinates(lat=wh.coordinates.lat, lon=wh.coordinates.lon)

            elif target_status == DeliveryStatus.FAILED:
                if prop.status == DeliveryStatus.APPROVED and wh:
                    for field in ("water_liters", "food_packs", "medical_kits"):
                        qty = getattr(prop.supplies, field)
                        setattr(
                            wh.reserved_stock,
                            field,
                            max(0, getattr(wh.reserved_stock, field) - qty),
                        )
                        setattr(
                            wh.available_stock,
                            field,
                            getattr(wh.available_stock, field) + qty,
                        )
                if veh and wh:
                    veh.status = VehicleStatus.AVAILABLE
                    veh.assigned_delivery_id = None
                    veh.tracking_mode = "depot-standby"
                    veh.coordinates = Coordinates(lat=wh.coordinates.lat, lon=wh.coordinates.lon)
                prop.failure_reason = note or "Delivery marked failed during execution."

            now = _now_iso()
            prop.status = target_status
            prop.updated_at = now
            prop.milestones.append(
                DeliveryMilestone(
                    status=target_status,
                    timestamp=now,
                    note=note or f"Delivery progressed to {target_status.value}.",
                    actor=actor,
                )
            )
            self._append_audit(
                actor,
                f"delivery.{target_status.value.lower()}",
                "delivery",
                prop.id,
                f"Transitioned {prop.id} to {target_status.value}.",
            )
            self._persist_locked()
            await self.event_bus.publish(
                "delivery.status_changed",
                {"delivery_id": prop.id, "status": target_status.value},
            )
            return prop.model_copy(deep=True)

    def _build_dashboard_locked(self) -> DashboardResponse:
        assert self.optimisation is not None
        assert self.briefing is not None

        scenarios = list_scenarios()
        active_meta = next((s for s in scenarios if s.id == self.active_scenario_id), scenarios[0])

        total_pop = sum(c.population for c in self.communities)
        avail_vehicles = sum(1 for v in self.vehicles if v.status == VehicleStatus.AVAILABLE)
        delivered_count = sum(1 for d in self.deliveries if d.status == DeliveryStatus.DELIVERED)
        active_or_pending = [d for d in self.deliveries if d.status != DeliveryStatus.REJECTED]
        completion_pct = (
            round((delivered_count / len(active_or_pending) * 100.0), 1)
            if active_or_pending
            else 0.0
        )
        total_water_deficit = sum(a.net_deficit.water_liters for a in self.demand_assessments)
        total_med_deficit = sum(a.net_deficit.medical_kits for a in self.demand_assessments)

        kpis = DashboardKPIs(
            active_incidents=len(self.emergency_incidents),
            total_communities=len(self.communities),
            affected_population=total_pop,
            critical_shortages_units=total_water_deficit + total_med_deficit,
            available_vehicles=avail_vehicles,
            total_vehicles=len(self.vehicles),
            delivery_completion_pct=completion_pct,
            delivered_count=delivered_count,
            total_proposals=len(active_or_pending),
            active_road_closures=sum(1 for h in self.hazards if h.active),
        )

        if self.db.backend_label == "firestore-persistent":
            persistence_msg = "Connected to Google Cloud Firestore persistent database."
        elif self.db.backend_label == "postgresql-persistent":
            persistence_msg = "Connected to external managed PostgreSQL database."
        else:
            persistence_msg = (
                "SQLite local persistence enabled (configure GCP_PROJECT_ID for Firestore "
                "or DATABASE_URL for managed PostgreSQL in production)."
            )

        return DashboardResponse(
            active_scenario_id=self.active_scenario_id,
            active_scenario_name=active_meta.name,
            available_scenarios=scenarios,
            simulation_tick=self.simulation_tick,
            last_run_at=self.last_run_at,
            pipeline_duration_ms=self.pipeline_duration_ms,
            database_backend=self.db.backend_label,
            persistence_notice=persistence_msg,
            prototype_notice=(
                "SYSTEM ADVISORY: Scenario data and simulated positions require human authorisation and field safety verification before real-world dispatch."
            ),
            kpis=kpis,
            emergency_incidents=self.emergency_incidents,
            incident_assessments=self.incident_assessments,
            incidents=self.communities,
            demand_assessments=self.demand_assessments,
            warehouses=self.warehouses,
            vehicles=self.vehicles,
            hazards=self.hazards,
            weather=self.weather,
            disaster_feed=self.disaster_feed,
            routes=self.routes,
            deliveries=self.deliveries,
            optimisation=self.optimisation,
            agents=self.agents,
            timeline=self.timeline,
            run_history=list(reversed(self.run_history)),
            alerts=self.alerts,
            briefing=self.briefing,
            audit_log=list(reversed(self.audit_log)),
            weights=self.weights,
        )

    async def get_dashboard(self) -> DashboardResponse:
        await self.ensure_initialized()
        async with self._lock:
            return self._build_dashboard_locked()

    async def get_incidents(self) -> IncidentsResponse:
        await self.ensure_initialized()
        async with self._lock:
            return IncidentsResponse(
                emergency_incidents=self.emergency_incidents,
                incident_assessments=self.incident_assessments,
                incidents=self.communities,
                assessments=self.demand_assessments,
                weights=self.weights,
            )

    async def get_inventory(self) -> InventoryResponse:
        await self.ensure_initialized()
        async with self._lock:
            avail = SupplyBundle(
                water_liters=sum(w.available_stock.water_liters for w in self.warehouses),
                food_packs=sum(w.available_stock.food_packs for w in self.warehouses),
                medical_kits=sum(w.available_stock.medical_kits for w in self.warehouses),
            )
            res = SupplyBundle(
                water_liters=sum(w.reserved_stock.water_liters for w in self.warehouses),
                food_packs=sum(w.reserved_stock.food_packs for w in self.warehouses),
                medical_kits=sum(w.reserved_stock.medical_kits for w in self.warehouses),
            )
            disp = SupplyBundle(
                water_liters=sum(w.dispatched_stock.water_liters for w in self.warehouses),
                food_packs=sum(w.dispatched_stock.food_packs for w in self.warehouses),
                medical_kits=sum(w.dispatched_stock.medical_kits for w in self.warehouses),
            )
            req_w = sum(a.net_deficit.water_liters for a in self.demand_assessments)
            req_f = sum(a.net_deficit.food_packs for a in self.demand_assessments)
            req_m = sum(a.net_deficit.medical_kits for a in self.demand_assessments)
            deficit = SupplyBundle(
                water_liters=max(0, req_w - avail.water_liters),
                food_packs=max(0, req_f - avail.food_packs),
                medical_kits=max(0, req_m - avail.medical_kits),
            )
            return InventoryResponse(
                warehouses=self.warehouses,
                aggregate_available=avail,
                aggregate_reserved=res,
                aggregate_dispatched=disp,
                aggregate_deficit=deficit,
            )

    async def get_fleet(self) -> FleetResponse:
        await self.ensure_initialized()
        async with self._lock:
            avail = [v for v in self.vehicles if v.status == VehicleStatus.AVAILABLE]
            assigned = [
                v
                for v in self.vehicles
                if v.status in (VehicleStatus.ASSIGNED, VehicleStatus.EN_ROUTE)
            ]
            unavail = [v for v in self.vehicles if v.status == VehicleStatus.UNAVAILABLE]
            return FleetResponse(
                vehicles=self.vehicles,
                available_count=len(avail),
                assigned_count=len(assigned),
                unavailable_count=len(unavail),
                total_available_capacity_kg=round(sum(v.capacity_kg for v in avail), 1),
            )

    async def get_agents(self) -> AgentsResponse:
        await self.ensure_initialized()
        async with self._lock:
            assert self.briefing is not None
            return AgentsResponse(
                pipeline_duration_ms=self.pipeline_duration_ms,
                agents=self.agents,
                timeline=self.timeline,
                run_history=list(reversed(self.run_history)),
                briefing=self.briefing,
            )

    async def get_weather(self, refresh: bool = False) -> WeatherResponse:
        await self.ensure_initialized()
        async with self._lock:
            if refresh:
                _, _, _, _, _, _, wx_payload = await self.orchestrator.weather_agent.run(
                    self.emergency_incidents, self.communities, force_refresh=True
                )
                self.weather = wx_payload[0]
                self.disaster_feed = wx_payload[1]
                await self.event_bus.publish(
                    "weather.updated",
                    {"count": len(self.weather), "feed_connected": self.disaster_feed.connected},
                )
            return WeatherResponse(
                observations=self.weather,
                cached_ttl_seconds=self.settings.weather_cache_ttl_seconds,
            )

    async def get_deliveries(self) -> DeliveriesResponse:
        await self.ensure_initialized()
        async with self._lock:
            assert self.optimisation is not None
            return DeliveriesResponse(
                deliveries=self.deliveries,
                optimisation=self.optimisation,
            )

    async def get_routes(self) -> RoutesResponse:
        await self.ensure_initialized()
        async with self._lock:
            return RoutesResponse(routes=self.routes, hazards=self.hazards)

    async def get_events_history(self) -> EventsHistoryResponse:
        return EventsHistoryResponse(events=self.event_bus.get_history())

    async def get_audit_logs_paginated(
        self, limit: int = 20, offset: int = 0
    ) -> AuditLogsPageResponse:
        await self.ensure_initialized()
        async with self._lock:
            items = list(reversed(self.audit_log))
            total = len(items)
            page = items[offset : offset + limit]
            return AuditLogsPageResponse(items=page, total=total, limit=limit, offset=offset)
