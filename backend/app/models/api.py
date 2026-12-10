"""API request and response schemas for Ripple-Rescue."""

from typing import List, Optional

from pydantic import BaseModel, Field

from backend.app.gcp.firebase_auth import UserRole
from backend.app.gcp.storage_service import IncidentDocumentRecord
from backend.app.models.domain import (
    AffectedCommunity,
    AgentExecutionReport,
    AgentTimelineEvent,
    AuditLogEntry,
    CommunityDemandAssessment,
    Coordinates,
    CriticalAlert,
    DeliveryProposal,
    DeliveryStatus,
    DemandWeights,
    DisasterFeedStatus,
    EmergencyIncident,
    GeocodedLocation,
    HazardZone,
    IncidentExposureAssessment,
    IncidentLifecycleStatus,
    OperationalBriefing,
    OptimisationComparison,
    OrchestrationRunTrace,
    RealtimeEvent,
    RouteAssessment,
    ScenarioSummary,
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
    database_backend: str
    active_scenario_id: str
    simulation_tick: int
    persistence_notice: str


class SimulationRunRequest(BaseModel):
    weights: Optional[DemandWeights] = None
    refresh_weather: bool = False
    triggered_by: str = "operator"


class ScenarioSwitchRequest(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=64)


class CreateIncidentRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    incident_type: str = Field(..., min_length=2, max_length=80)
    location_name: str = Field(..., min_length=2, max_length=120)
    region: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=100)
    coordinates: Coordinates
    severity_score: float = Field(..., ge=0.05, le=1.0)
    affected_population: int = Field(..., ge=1, le=50_000_000)
    notes: str = Field(default="", max_length=500)
    create_initial_community: bool = True
    initial_supplies: Optional[SupplyBundle] = None
    vulnerability_index: float = Field(default=0.75, ge=0.0, le=1.0)


class UpdateIncidentRequest(BaseModel):
    severity_score: Optional[float] = Field(default=None, ge=0.05, le=1.0)
    affected_population: Optional[int] = Field(default=None, ge=1, le=50_000_000)
    status: Optional[IncidentLifecycleStatus] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class CreateCommunityRequest(BaseModel):
    incident_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=2, max_length=120)
    district: str = Field(default="", max_length=100)
    coordinates: Coordinates
    population: int = Field(..., ge=1, le=20_000_000)
    severity_score: float = Field(..., ge=0.05, le=1.0)
    vulnerability_index: float = Field(default=0.70, ge=0.0, le=1.0)
    available_supplies: SupplyBundle = Field(default_factory=SupplyBundle)
    notes: str = Field(default="", max_length=400)


class CreateWarehouseRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    region: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=100)
    coordinates: Coordinates
    initial_stock: SupplyBundle


class UpdateWarehouseStockRequest(BaseModel):
    water_liters: int = Field(..., ge=0, le=50_000_000)
    food_packs: int = Field(..., ge=0, le=50_000_000)
    medical_kits: int = Field(..., ge=0, le=5_000_000)


class CreateVehicleRequest(BaseModel):
    callsign: str = Field(..., min_length=2, max_length=100)
    vehicle_type: str = Field(..., min_length=2, max_length=60)
    driver_name: str = Field(default="Assigned Operator", min_length=2, max_length=80)
    home_warehouse_id: str = Field(..., min_length=1)
    capacity_kg: float = Field(..., gt=10.0, le=100_000.0)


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
    radius_km: Optional[float] = Field(default=1.2, gt=0.1, le=50.0)
    weights: Optional[DemandWeights] = None


class DeliveryDecisionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
    actor: str = Field(default="dispatcher", max_length=80)


class DeliveryStatusUpdateRequest(BaseModel):
    status: DeliveryStatus
    note: Optional[str] = Field(default=None, max_length=300)
    actor: str = Field(default="dispatcher", max_length=80)


class DashboardKPIs(BaseModel):
    active_incidents: int
    total_communities: int
    affected_population: int
    critical_shortages_units: int
    available_vehicles: int
    total_vehicles: int
    delivery_completion_pct: float
    delivered_count: int
    total_proposals: int
    active_road_closures: int


class DashboardResponse(BaseModel):
    active_scenario_id: str
    active_scenario_name: str
    available_scenarios: List[ScenarioSummary]
    simulation_tick: int
    last_run_at: str
    pipeline_duration_ms: float
    database_backend: str
    persistence_notice: str
    prototype_notice: str
    kpis: DashboardKPIs
    emergency_incidents: List[EmergencyIncident]
    incident_assessments: List[IncidentExposureAssessment]
    incidents: List[AffectedCommunity]
    demand_assessments: List[CommunityDemandAssessment]
    warehouses: List[Warehouse]
    vehicles: List[Vehicle]
    hazards: List[HazardZone]
    weather: List[WeatherObservation]
    disaster_feed: DisasterFeedStatus
    routes: List[RouteAssessment]
    deliveries: List[DeliveryProposal]
    optimisation: OptimisationComparison
    agents: List[AgentExecutionReport]
    timeline: List[AgentTimelineEvent]
    run_history: List[OrchestrationRunTrace]
    alerts: List[CriticalAlert]
    briefing: OperationalBriefing
    audit_log: List[AuditLogEntry]
    weights: DemandWeights


class GeocodeSearchResponse(BaseModel):
    query: str
    results: List[GeocodedLocation]
    error: Optional[str] = None


class IncidentsResponse(BaseModel):
    emergency_incidents: List[EmergencyIncident]
    incident_assessments: List[IncidentExposureAssessment]
    incidents: List[AffectedCommunity]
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
    run_history: List[OrchestrationRunTrace]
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


class EventsHistoryResponse(BaseModel):
    events: List[RealtimeEvent]


class AuthUserResponse(BaseModel):
    uid: str
    email: Optional[str] = None
    role: UserRole
    auth_source: str
    auth_required: bool
    allow_dev_role_headers: bool


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=2000)
    target_language: str = Field(..., pattern="^(en|te|hi)$")
    source_language: str = Field(default="en", pattern="^(en|te|hi)$")


class TranslateResponse(BaseModel):
    original_text: str
    translated_text: str
    source_language: str
    target_language: str
    language_name: str
    preserved_numbers: List[str]
    numbers_preserved_intact: bool
    provider: str
    requires_human_review: bool
    review_notice: str


class DraftNoticeRequest(BaseModel):
    community_name: str = Field(..., min_length=2, max_length=120)
    supplies_summary: str = Field(..., min_length=2, max_length=300)
    eta_minutes: float = Field(..., gt=0, le=2880)


class DraftNoticeResponse(BaseModel):
    english_message: str
    safety_note: str
    source: str


class DocumentsListResponse(BaseModel):
    documents: List[IncidentDocumentRecord]


class AuditLogsPageResponse(BaseModel):
    items: List[AuditLogEntry]
    total: int
    limit: int
    offset: int


class GCPServiceStatusItem(BaseModel):
    service: str
    status: str
    mode: str
    details: str


class GCPStatusResponse(BaseModel):
    project_id_configured: bool
    persistence_backend: str
    services: List[GCPServiceStatusItem]
