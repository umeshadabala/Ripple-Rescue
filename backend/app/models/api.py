"""API request and response schemas for Ripple-Rescue."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field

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
    Vehicle,
    Warehouse,
    WeatherObservation,
)


class ErrorResponse(BaseModel):
    error: str
    detail: str
    code: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    gemini_configured: bool
    simulation_tick: int
    persistence_mode: str = "in-memory-ephemeral-demo"


class SimulationRunRequest(BaseModel):
    weights: Optional[DemandWeights] = None
    refresh_weather: bool = False


class ScenarioUpdateRequest(BaseModel):
    action: str = Field(
        ...,
        description="One of: toggle_road_closure, add_road_closure, toggle_vehicle_breakdown, update_weights",
    )
    target_id: Optional[str] = None
    active: Optional[bool] = None
    reason: Optional[str] = None
    name: Optional[str] = None
    coordinates: Optional[Coordinates] = None
    radius_km: Optional[float] = Field(default=1.2, gt=0.1, le=25.0)
    weights: Optional[DemandWeights] = None


class DeliveryStatusUpdateRequest(BaseModel):
    status: DeliveryStatus


class DashboardResponse(BaseModel):
    simulation_tick: int
    last_run_at: str
    pipeline_duration_ms: float
    persistence_notice: str
    prototype_notice: str
    kpis: Dict[str, object]
    incidents: List[CommunityIncident]
    demand_assessments: List[CommunityDemandAssessment]
    warehouses: List[Warehouse]
    vehicles: List[Vehicle]
    hazards: List[HazardZone]
    weather: List[WeatherObservation]
    routes: List[RouteAssessment]
    deliveries: List[DeliveryProposal]
    optimisation: OptimisationComparison
    agents: List[AgentExecutionReport]
    timeline: List[AgentTimelineEvent]
    alerts: List[CriticalAlert]
    briefing: OperationalBriefing
    weights: DemandWeights


class IncidentsResponse(BaseModel):
    incidents: List[CommunityIncident]
    assessments: List[CommunityDemandAssessment]
    weights: DemandWeights


class InventoryResponse(BaseModel):
    warehouses: List[Warehouse]
    aggregate_available: SupplyBundle
    aggregate_reserved: SupplyBundle
    aggregate_dispatched: SupplyBundle
    aggregate_deficit: SupplyBundle


class FleetResponse(BaseModel):
    vehicles: List[Vehicle]
    available_count: int
    assigned_count: int
    unavailable_count: int
    total_available_capacity_kg: float


class AgentsResponse(BaseModel):
    pipeline_duration_ms: float
    agents: List[AgentExecutionReport]
    timeline: List[AgentTimelineEvent]
    briefing: OperationalBriefing


class WeatherResponse(BaseModel):
    observations: List[WeatherObservation]
    cached_ttl_seconds: int


class DeliveriesResponse(BaseModel):
    deliveries: List[DeliveryProposal]
    optimisation: OptimisationComparison


class RoutesResponse(BaseModel):
    routes: List[RouteAssessment]
    hazards: List[HazardZone]
