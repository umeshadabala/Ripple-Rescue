"""FastAPI API routes for Ripple-Rescue."""

from fastapi import APIRouter, Depends, Query, Request

from backend.app.core.config import Settings, get_settings
from backend.app.core.rate_limiter import enforce_simulation_rate_limit
from backend.app.models.api import (
    AgentsResponse,
    DashboardResponse,
    DeliveriesResponse,
    DeliveryStatusUpdateRequest,
    ErrorResponse,
    FleetResponse,
    HealthResponse,
    IncidentsResponse,
    InventoryResponse,
    RoutesResponse,
    ScenarioUpdateRequest,
    SimulationRunRequest,
    WeatherResponse,
)
from backend.app.models.domain import DeliveryProposal
from backend.app.services.state_store import SimulationStateStore

router = APIRouter(prefix="/api", tags=["ripple-rescue"])


def get_store(request: Request) -> SimulationStateStore:
    """Retrieve the application-scoped SimulationStateStore."""
    return request.app.state.store


@router.get("/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service health status without exposing secrets."""
    store: SimulationStateStore = request.app.state.store
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version="1.0.0",
        gemini_configured=bool((settings.gemini_api_key or "").strip()),
        simulation_tick=store.simulation_tick,
    )


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Return full consolidated operational dashboard state."""
    return await store.get_dashboard()


@router.get("/incidents", response_model=IncidentsResponse)
async def get_incidents(
    store: SimulationStateStore = Depends(get_store),
) -> IncidentsResponse:
    """Return affected communities and demand priority assessments."""
    return await store.get_incidents()


@router.get("/inventory", response_model=InventoryResponse)
async def get_inventory(
    store: SimulationStateStore = Depends(get_store),
) -> InventoryResponse:
    """Return warehouse stock, reservations, dispatches, and aggregate shortages."""
    return await store.get_inventory()


@router.get("/fleet", response_model=FleetResponse)
async def get_fleet(
    store: SimulationStateStore = Depends(get_store),
) -> FleetResponse:
    """Return vehicle fleet status, capacity, and active delivery assignments."""
    return await store.get_fleet()


@router.get("/agents", response_model=AgentsResponse)
async def get_agents(
    store: SimulationStateStore = Depends(get_store),
) -> AgentsResponse:
    """Return specialist agent reports, event timeline, and operational briefing."""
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
    """Trigger full 10-stage EmergencyOrchestrator pipeline and recalculate proposals."""
    return await store.run_simulation(
        weights=payload.weights, refresh_weather=payload.refresh_weather
    )


@router.post(
    "/simulation/scenario",
    response_model=DashboardResponse,
    dependencies=[Depends(enforce_simulation_rate_limit)],
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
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
    """Reset the Vijayawada-Krishna flood simulation to its clean baseline state."""
    return await store.reset_scenario()


@router.post(
    "/deliveries/{delivery_id}/approve",
    response_model=DeliveryProposal,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def approve_delivery(
    delivery_id: str,
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Approve a pending delivery proposal and atomically reserve warehouse stock and vehicle."""
    return await store.approve_delivery(delivery_id)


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
    return await store.update_delivery_status(delivery_id, payload.status)
