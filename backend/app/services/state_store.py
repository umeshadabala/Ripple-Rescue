"""Thread/async-safe in-memory state store for the single-instance Cloud Run demo."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException, status

from backend.app.agents.orchestrator import EmergencyOrchestrator
from backend.app.core.config import Settings
from backend.app.models.api import (
    AgentsResponse,
    DashboardResponse,
    DeliveriesResponse,
    FleetResponse,
    IncidentsResponse,
    InventoryResponse,
    RoutesResponse,
    ScenarioUpdateRequest,
    WeatherResponse,
)
from backend.app.models.domain import (
    AgentExecutionReport,
    AgentTimelineEvent,
    CommunityDemandAssessment,
    CommunityIncident,
    Coordinates,
    CriticalAlert,
    DeliveryProposal,
    DeliveryStatus,
    DemandWeights,
    HazardZone,
    OperationalBriefing,
    OptimisationComparison,
    RouteAssessment,
    SupplyBundle,
    VALID_DELIVERY_TRANSITIONS,
    Vehicle,
    VehicleStatus,
    Warehouse,
    WeatherObservation,
)
from backend.app.services.routing_client import RoutingClient
from backend.app.services.scenario_data import (
    build_initial_communities,
    build_initial_hazards,
    build_initial_vehicles,
    build_initial_warehouses,
)
from backend.app.services.weather_client import WeatherClient


class SimulationStateStore:
    """Async-lock-guarded simulation state with atomic stock & fleet transitions."""

    def __init__(
        self,
        settings: Settings,
        weather_client: Optional[WeatherClient] = None,
        routing_client: Optional[RoutingClient] = None,
    ) -> None:
        self.settings = settings
        self.weather_client = weather_client or WeatherClient(settings)
        self.routing_client = routing_client or RoutingClient(settings)
        self.orchestrator = EmergencyOrchestrator(
            settings, self.weather_client, self.routing_client
        )
        self._lock = asyncio.Lock()
        self._initialized = False
        self._reset_fields()

    def _reset_fields(self) -> None:
        self.simulation_tick: int = 0
        self.last_run_at: str = datetime.now(timezone.utc).isoformat()
        self.pipeline_duration_ms: float = 0.0
        self.weights: DemandWeights = DemandWeights()
        self.communities: List[CommunityIncident] = build_initial_communities()
        self.warehouses: List[Warehouse] = build_initial_warehouses()
        self.vehicles: List[Vehicle] = build_initial_vehicles()
        self.hazards: List[HazardZone] = build_initial_hazards()
        self.weather: List[WeatherObservation] = []
        self.demand_assessments: List[CommunityDemandAssessment] = []
        self.routes: List[RouteAssessment] = []
        self.deliveries: List[DeliveryProposal] = []
        self.optimisation: Optional[OptimisationComparison] = None
        self.agents: List[AgentExecutionReport] = []
        self.timeline: List[AgentTimelineEvent] = []
        self.alerts: List[CriticalAlert] = []
        self.briefing: Optional[OperationalBriefing] = None

    async def ensure_initialized(self) -> None:
        """Lazily run the initial simulation cycle if not yet populated."""
        if self._initialized:
            return
        async with self._lock:
            if not self._initialized:
                await self._run_orchestrator_locked(refresh_weather=False)
                self._initialized = True

    async def _run_orchestrator_locked(self, refresh_weather: bool = False) -> None:
        """Execute orchestrator while preserving already-approved/active deliveries."""
        preserved = [
            d for d in self.deliveries if d.status != DeliveryStatus.PENDING_APPROVAL
        ]
        output = await self.orchestrator.run(
            communities=self.communities,
            warehouses=self.warehouses,
            vehicles=self.vehicles,
            hazards=self.hazards,
            weights=self.weights,
            refresh_weather=refresh_weather,
            existing_proposals=preserved,
        )
        self.simulation_tick += 1
        self.last_run_at = datetime.now(timezone.utc).isoformat()
        self.pipeline_duration_ms = output.pipeline_duration_ms
        self.weather = output.weather
        self.demand_assessments = output.demand_assessments
        self.routes = output.routes
        self.deliveries = output.proposals
        self.optimisation = output.optimisation
        self.agents = output.agents
        self.timeline = output.timeline
        self.alerts = output.alerts
        self.briefing = output.briefing

    async def run_simulation(
        self,
        weights: Optional[DemandWeights] = None,
        refresh_weather: bool = False,
    ) -> DashboardResponse:
        async with self._lock:
            if weights is not None:
                self.weights = weights
            await self._run_orchestrator_locked(refresh_weather=refresh_weather)
            self._initialized = True
            return self._build_dashboard_locked()

    async def reset_scenario(self) -> DashboardResponse:
        async with self._lock:
            self.weather_client.clear_cache()
            self.routing_client.clear_cache()
            self._reset_fields()
            await self._run_orchestrator_locked(refresh_weather=False)
            self._initialized = True
            return self._build_dashboard_locked()

    async def apply_scenario_update(
        self, req: ScenarioUpdateRequest
    ) -> DashboardResponse:
        async with self._lock:
            if req.action == "toggle_road_closure":
                hz = next((h for h in self.hazards if h.id == req.target_id), None)
                if hz is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Hazard zone '{req.target_id}' not found.",
                    )
                hz.active = (not hz.active) if req.active is None else req.active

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
                        or "Operator-simulated road closure during flood response.",
                        is_simulated=True,
                    )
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
                else:
                    # If the vehicle has an APPROVED (not yet dispatched) delivery, release its reservation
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
                            self.deliveries = [
                                d for d in self.deliveries if d.id != linked.id
                            ]
                        elif linked and linked.status in (
                            DeliveryStatus.DISPATCHED,
                            DeliveryStatus.IN_TRANSIT,
                        ):
                            raise HTTPException(
                                status_code=status.HTTP_409_CONFLICT,
                                detail=f"Vehicle {veh.id} is currently {linked.status.value}; complete delivery before taking offline.",
                            )
                    veh.status = VehicleStatus.UNAVAILABLE
                    veh.assigned_delivery_id = None
                    veh.breakdown_reason = (
                        req.reason or "Simulated mechanical breakdown / axle failure"
                    )

            elif req.action == "update_weights":
                if req.weights is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="update_weights requires 'weights' payload.",
                    )
                self.weights = req.weights

            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported scenario action '{req.action}'.",
                )

            await self._run_orchestrator_locked(refresh_weather=False)
            self._initialized = True
            return self._build_dashboard_locked()

    async def approve_delivery(self, delivery_id: str) -> DeliveryProposal:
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

            # Verify sufficient available stock before mutating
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

            # Atomic stock reservation & vehicle lock
            for field in ("water_liters", "food_packs", "medical_kits"):
                needed = getattr(prop.supplies, field)
                setattr(wh.available_stock, field, getattr(wh.available_stock, field) - needed)
                setattr(wh.reserved_stock, field, getattr(wh.reserved_stock, field) + needed)

            veh.status = VehicleStatus.ASSIGNED
            veh.assigned_delivery_id = prop.id
            prop.status = DeliveryStatus.APPROVED
            prop.updated_at = datetime.now(timezone.utc).isoformat()
            return prop.model_copy(deep=True)

    async def update_delivery_status(
        self, delivery_id: str, target_status: DeliveryStatus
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
                    # Move vehicle marker midway along corridor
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
                    veh.coordinates = Coordinates(
                        lat=wh.coordinates.lat, lon=wh.coordinates.lon
                    )

            prop.status = target_status
            prop.updated_at = datetime.now(timezone.utc).isoformat()
            return prop.model_copy(deep=True)

    async def _ensure_unlocked(self) -> None:
        if not self._initialized:
            await self._run_orchestrator_locked(refresh_weather=False)
            self._initialized = True

    def _build_dashboard_locked(self) -> DashboardResponse:
        assert self.optimisation is not None
        assert self.briefing is not None

        total_pop = sum(c.population for c in self.communities)
        avail_vehicles = sum(
            1 for v in self.vehicles if v.status == VehicleStatus.AVAILABLE
        )
        total_vehicles = len(self.vehicles)
        delivered_count = sum(
            1 for d in self.deliveries if d.status == DeliveryStatus.DELIVERED
        )
        completion_pct = (
            round((delivered_count / len(self.deliveries) * 100.0), 1)
            if self.deliveries
            else 0.0
        )
        total_water_deficit = sum(a.net_deficit.water_liters for a in self.demand_assessments)
        total_med_deficit = sum(a.net_deficit.medical_kits for a in self.demand_assessments)

        kpis = {
            "active_incidents": len(self.communities),
            "affected_population": total_pop,
            "critical_shortages_units": total_water_deficit + total_med_deficit,
            "available_vehicles": avail_vehicles,
            "total_vehicles": total_vehicles,
            "delivery_completion_pct": completion_pct,
            "delivered_count": delivered_count,
            "total_proposals": len(self.deliveries),
            "active_road_closures": sum(1 for h in self.hazards if h.active),
        }

        return DashboardResponse(
            simulation_tick=self.simulation_tick,
            last_run_at=self.last_run_at,
            pipeline_duration_ms=self.pipeline_duration_ms,
            persistence_notice=(
                "Demo state uses single-instance in-memory storage (ephemeral on Cloud Run restart; resettable anytime)."
            ),
            prototype_notice=(
                "PROTOTYPE ONLY: Simulated disaster logistics requiring human authorisation and independent safety verification."
            ),
            kpis=kpis,
            incidents=self.communities,
            demand_assessments=self.demand_assessments,
            warehouses=self.warehouses,
            vehicles=self.vehicles,
            hazards=self.hazards,
            weather=self.weather,
            routes=self.routes,
            deliveries=self.deliveries,
            optimisation=self.optimisation,
            agents=self.agents,
            timeline=self.timeline,
            alerts=self.alerts,
            briefing=self.briefing,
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
                v for v in self.vehicles if v.status in (VehicleStatus.ASSIGNED, VehicleStatus.EN_ROUTE)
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
                briefing=self.briefing,
            )

    async def get_weather(self, refresh: bool = False) -> WeatherResponse:
        await self.ensure_initialized()
        async with self._lock:
            if refresh:
                _, _, wx = await self.orchestrator.weather_agent.run(
                    self.communities, force_refresh=True
                )
                self.weather = wx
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
