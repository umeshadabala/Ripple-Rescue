"""FastAPI API routes and WebSocket real-time event stream for Ripple-Rescue."""

import asyncio
from datetime import datetime, timezone
from typing import List, cast

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)

from backend.app.core.config import Settings, get_settings
from backend.app.core.rate_limiter import enforce_simulation_rate_limit
from backend.app.models.api import (
    AgentsResponse,
    CreateCommunityRequest,
    CreateIncidentRequest,
    CreateVehicleRequest,
    CreateWarehouseRequest,
    DashboardResponse,
    DeliveriesResponse,
    DeliveryDecisionRequest,
    DeliveryStatusUpdateRequest,
    ErrorResponse,
    EventsHistoryResponse,
    FleetResponse,
    GeocodeSearchResponse,
    HealthResponse,
    IncidentsResponse,
    InventoryResponse,
    RoutesResponse,
    ScenarioSwitchRequest,
    ScenarioUpdateRequest,
    SimulationRunRequest,
    UpdateIncidentRequest,
    UpdateWarehouseStockRequest,
    WeatherResponse,
)
from backend.app.models.domain import DeliveryProposal, ScenarioSummary
from backend.app.services.scenario_data import list_scenarios
from backend.app.services.state_store import SimulationStateStore

router = APIRouter(prefix="/api", tags=["ripple-rescue"])


def get_store(request: Request) -> SimulationStateStore:
    """Retrieve the application-scoped SimulationStateStore."""
    return cast(SimulationStateStore, request.app.state.store)


@router.get("/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service health, DB backend, and configuration status without secrets."""
    store: SimulationStateStore = request.app.state.store
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version="2.0.0",
        gemini_configured=bool((settings.gemini_api_key or "").strip()),
        database_backend=store.db.backend_label,
        active_scenario_id=store.active_scenario_id,
        simulation_tick=store.simulation_tick,
        persistence_notice=(
            "SQLite local persistence enabled (configure DATABASE_URL for managed PostgreSQL in production)."
            if store.db.backend_label == "sqlite-persistent-local"
            else "Managed PostgreSQL persistence active."
        ),
    )


@router.get("/geocode", response_model=GeocodeSearchResponse)
async def geocode_location(
    q: str = Query(..., min_length=2, max_length=120, description="City, district, or place name."),
    limit: int = Query(default=5, ge=1, le=10),
    store: SimulationStateStore = Depends(get_store),
) -> GeocodeSearchResponse:
    """Search global locations via public geocoding providers."""
    return await store.search_locations(q, limit=limit)


@router.get("/scenarios", response_model=List[ScenarioSummary])
async def get_scenarios() -> List[ScenarioSummary]:
    """List selectable multi-location demonstration scenarios."""
    return list_scenarios()


@router.post(
    "/scenarios/switch",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
)
async def switch_scenario(
    payload: ScenarioSwitchRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Switch active region/scenario without restarting the server."""
    return await store.switch_scenario(payload.scenario_id)


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Return full consolidated multi-location operational dashboard state."""
    return await store.get_dashboard()


@router.get("/incidents", response_model=IncidentsResponse)
async def get_incidents(
    store: SimulationStateStore = Depends(get_store),
) -> IncidentsResponse:
    """Return emergency incidents, exposure assessments, affected communities, and demand rankings."""
    return await store.get_incidents()


@router.post(
    "/incidents",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
)
async def create_incident(
    payload: CreateIncidentRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Create a new emergency incident (with optional initial community) at any global coordinates."""
    return await store.create_incident(payload)


@router.patch(
    "/incidents/{incident_id}",
    response_model=DashboardResponse,
    responses={404: {"model": ErrorResponse}},
)
async def update_incident(
    incident_id: str,
    payload: UpdateIncidentRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Update incident severity, population, or lifecycle status and recalculate."""
    return await store.update_incident(incident_id, payload)


@router.post(
    "/communities",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
    responses={404: {"model": ErrorResponse}},
)
async def create_community(
    payload: CreateCommunityRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Add an affected community linked to an existing incident."""
    return await store.create_community(payload)


@router.get("/inventory", response_model=InventoryResponse)
async def get_inventory(
    store: SimulationStateStore = Depends(get_store),
) -> InventoryResponse:
    """Return warehouse stock, reservations, dispatches, and aggregate shortages."""
    return await store.get_inventory()


@router.post(
    "/warehouses",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
)
async def create_warehouse(
    payload: CreateWarehouseRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Register a new relief supply warehouse at any coordinates."""
    return await store.create_warehouse(payload)


@router.put(
    "/warehouses/{warehouse_id}/stock",
    response_model=DashboardResponse,
    responses={404: {"model": ErrorResponse}},
)
async def update_warehouse_stock(
    warehouse_id: str,
    payload: UpdateWarehouseStockRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Update available stock at a warehouse and recalculate allocation."""
    return await store.update_warehouse_stock(warehouse_id, payload)


@router.get("/fleet", response_model=FleetResponse)
async def get_fleet(
    store: SimulationStateStore = Depends(get_store),
) -> FleetResponse:
    """Return vehicle fleet status, capacity, and active delivery assignments."""
    return await store.get_fleet()


@router.post(
    "/vehicles",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
    responses={404: {"model": ErrorResponse}},
)
async def create_vehicle(
    payload: CreateVehicleRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Register a new response vehicle assigned to an existing warehouse."""
    return await store.create_vehicle(payload)


@router.get("/agents", response_model=AgentsResponse)
async def get_agents(
    store: SimulationStateStore = Depends(get_store),
) -> AgentsResponse:
    """Return 9 specialist agent reports, execution trace history, and briefing."""
    return await store.get_agents()


@router.get("/weather", response_model=WeatherResponse)
async def get_weather(
    refresh: bool = Query(default=False, description="Force bypass of weather TTL cache."),
    store: SimulationStateStore = Depends(get_store),
) -> WeatherResponse:
    """Return cached or refreshed weather intelligence observations."""
    return await store.get_weather(refresh=refresh)


@router.get("/deliveries", response_model=DeliveriesResponse)
async def get_deliveries(
    store: SimulationStateStore = Depends(get_store),
) -> DeliveriesResponse:
    """Return delivery proposals and baseline vs optimised comparison."""
    return await store.get_deliveries()


@router.get("/routes", response_model=RoutesResponse)
async def get_routes(
    store: SimulationStateStore = Depends(get_store),
) -> RoutesResponse:
    """Return evaluated corridors and active simulated hazard/road closure zones."""
    return await store.get_routes()


@router.get("/events/history", response_model=EventsHistoryResponse)
async def get_events_history(
    store: SimulationStateStore = Depends(get_store),
) -> EventsHistoryResponse:
    """Return recent sequenced real-time events for replay or diagnostics."""
    return await store.get_events_history()


@router.post(
    "/simulation/run",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
    responses={429: {"model": ErrorResponse}},
)
async def run_simulation(
    payload: SimulationRunRequest = SimulationRunRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Trigger full 9-agent EmergencyOrchestrator pipeline and recalculate proposals."""
    return await store.run_simulation(
        weights=payload.weights,
        refresh_weather=payload.refresh_weather,
        triggered_by=payload.triggered_by,
    )


@router.post(
    "/simulation/scenario",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def update_scenario(
    payload: ScenarioUpdateRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Mutate scenario parameters (road closures, vehicle breakdown, demand weights) and recalculate."""
    return await store.apply_scenario_update(payload)


@router.post(
    "/simulation/reset",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
)
async def reset_simulation(
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Reset the active scenario to its baseline seed state."""
    return await store.reset_scenario()


@router.post(
    "/deliveries/{delivery_id}/approve",
    response_model=DeliveryProposal,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def approve_delivery(
    delivery_id: str,
    payload: DeliveryDecisionRequest = DeliveryDecisionRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Approve a pending delivery proposal and atomically reserve warehouse stock and vehicle."""
    return await store.approve_delivery(delivery_id, actor=payload.actor, note=payload.reason)


@router.post(
    "/deliveries/{delivery_id}/reject",
    response_model=DeliveryProposal,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def reject_delivery(
    delivery_id: str,
    payload: DeliveryDecisionRequest = DeliveryDecisionRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Reject a pending delivery proposal with audit rationale."""
    return await store.reject_delivery(delivery_id, actor=payload.actor, reason=payload.reason)


@router.post(
    "/deliveries/{delivery_id}/status",
    response_model=DeliveryProposal,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def update_delivery_status(
    delivery_id: str,
    payload: DeliveryStatusUpdateRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Advance delivery status along the validated state machine."""
    return await store.update_delivery_status(
        delivery_id, payload.status, actor=payload.actor, note=payload.note
    )


@router.websocket("/ws")
async def realtime_events_ws(websocket: WebSocket) -> None:
    """WebSocket stream delivering real-time sequenced domain events with heartbeats."""
    await websocket.accept()
    store: SimulationStateStore = websocket.app.state.store
    queue = store.event_bus.subscribe()
    try:
        await websocket.send_json(
            {
                "event_id": "EVT-SYNC",
                "sequence": 0,
                "event_type": "connection.established",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": {"active_scenario_id": store.active_scenario_id},
            }
        )
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15.0)
                await websocket.send_json(event.model_dump())
            except asyncio.TimeoutError:
                await websocket.send_json(
                    {
                        "event_id": "EVT-HEARTBEAT",
                        "sequence": 0,
                        "event_type": "heartbeat",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "payload": {"status": "alive"},
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        store.event_bus.unsubscribe(queue)
