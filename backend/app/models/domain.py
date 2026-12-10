"""Core domain models for Ripple-Rescue multi-location emergency logistics."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, field_validator


class SupplyCategory(str, Enum):
    WATER_LITERS = "water_liters"
    FOOD_PACKS = "food_packs"
    MEDICAL_KITS = "medical_kits"


SUPPLY_UNIT_WEIGHT_KG: Dict[SupplyCategory, float] = {
    SupplyCategory.WATER_LITERS: 1.0,
    SupplyCategory.FOOD_PACKS: 1.2,
    SupplyCategory.MEDICAL_KITS: 3.0,
}

SUPPLY_PRIORITY_WEIGHTS: Dict[SupplyCategory, float] = {
    SupplyCategory.MEDICAL_KITS: 3.0,
    SupplyCategory.WATER_LITERS: 2.0,
    SupplyCategory.FOOD_PACKS: 1.2,
}


class SeverityTier(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"


class IncidentLifecycleStatus(str, Enum):
    ACTIVE = "ACTIVE"
    MONITORING = "MONITORING"
    RESOLVED = "RESOLVED"


class VehicleStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    ASSIGNED = "ASSIGNED"
    EN_ROUTE = "EN_ROUTE"
    UNAVAILABLE = "UNAVAILABLE"


class DeliveryStatus(str, Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DISPATCHED = "DISPATCHED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"


VALID_DELIVERY_TRANSITIONS: Dict[DeliveryStatus, List[DeliveryStatus]] = {
    DeliveryStatus.PENDING_APPROVAL: [DeliveryStatus.APPROVED, DeliveryStatus.REJECTED],
    DeliveryStatus.APPROVED: [DeliveryStatus.DISPATCHED, DeliveryStatus.FAILED],
    DeliveryStatus.REJECTED: [],
    DeliveryStatus.DISPATCHED: [DeliveryStatus.IN_TRANSIT, DeliveryStatus.FAILED],
    DeliveryStatus.IN_TRANSIT: [DeliveryStatus.DELIVERED, DeliveryStatus.FAILED],
    DeliveryStatus.DELIVERED: [],
    DeliveryStatus.FAILED: [],
}


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class Coordinates(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)


class SupplyBundle(BaseModel):
    water_liters: int = Field(0, ge=0)
    food_packs: int = Field(0, ge=0)
    medical_kits: int = Field(0, ge=0)

    def total_weight_kg(self) -> float:
        return round(
            self.water_liters * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.WATER_LITERS]
            + self.food_packs * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.FOOD_PACKS]
            + self.medical_kits * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.MEDICAL_KITS],
            2,
        )

    def total_units(self) -> int:
        return self.water_liters + self.food_packs + self.medical_kits

    def is_empty(self) -> bool:
        return self.total_units() == 0


class DemandWeights(BaseModel):
    severity_weight: float = Field(0.40, ge=0.0, le=1.0)
    vulnerability_weight: float = Field(0.25, ge=0.0, le=1.0)
    population_weight: float = Field(0.15, ge=0.0, le=1.0)
    deficit_weight: float = Field(0.20, ge=0.0, le=1.0)

    @field_validator("deficit_weight")
    @classmethod
    def check_non_zero_sum(cls, v: float, info: Any) -> float:
        data = info.data
        total = (
            float(data.get("severity_weight", 0.0))
            + float(data.get("vulnerability_weight", 0.0))
            + float(data.get("population_weight", 0.0))
            + v
        )
        if total <= 0:
            raise ValueError("At least one scoring weight must be greater than zero.")
        return v


class EmergencyIncident(BaseModel):
    id: str
    title: str
    incident_type: str
    location_name: str
    region: str
    country: str
    coordinates: Coordinates
    severity_score: float = Field(..., ge=0.0, le=1.0)
    affected_population: int = Field(..., ge=0)
    status: IncidentLifecycleStatus = IncidentLifecycleStatus.ACTIVE
    notes: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    is_simulated: bool = True
    data_source: Literal["scenario-sample", "manual-entry"] = "scenario-sample"


class AffectedCommunity(BaseModel):
    id: str
    incident_id: str
    name: str
    district: str
    coordinates: Coordinates
    population: int = Field(..., ge=0)
    severity_score: float = Field(..., ge=0.0, le=1.0)
    vulnerability_index: float = Field(..., ge=0.0, le=1.0)
    available_supplies: SupplyBundle
    notes: str = ""
    is_simulated: bool = True
    data_source: Literal["scenario-sample", "manual-entry"] = "scenario-sample"


class IncidentExposureAssessment(BaseModel):
    incident_id: str
    incident_title: str
    location_name: str
    base_severity: float
    weather_risk: SeverityTier
    weather_risk_multiplier: float
    nearby_hazard_count: int
    adjusted_severity: float
    escalation_tier: SeverityTier
    rationale: str


class CommunityDemandAssessment(BaseModel):
    community_id: str
    incident_id: str
    community_name: str
    population: int
    severity_score: float
    vulnerability_index: float
    priority_score: float
    priority_tier: SeverityTier
    gross_requirement: SupplyBundle
    available_supplies: SupplyBundle
    net_deficit: SupplyBundle
    priority_explanation: str


class Warehouse(BaseModel):
    id: str
    name: str
    region: str = ""
    country: str = ""
    coordinates: Coordinates
    initial_stock: SupplyBundle
    available_stock: SupplyBundle
    reserved_stock: SupplyBundle = Field(default_factory=SupplyBundle)
    dispatched_stock: SupplyBundle = Field(default_factory=SupplyBundle)
    is_simulated: bool = True
    data_source: Literal["scenario-sample", "manual-entry"] = "scenario-sample"


class Vehicle(BaseModel):
    id: str
    callsign: str
    vehicle_type: str
    driver_name: str = "Assigned Operator"
    home_warehouse_id: str
    coordinates: Coordinates
    capacity_kg: float = Field(..., gt=0)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    assigned_delivery_id: Optional[str] = None
    breakdown_reason: Optional[str] = None
    is_simulated: bool = True
    tracking_mode: Literal["simulated-position", "depot-standby"] = "depot-standby"


class HazardZone(BaseModel):
    id: str
    name: str
    hazard_type: Literal["road_closure", "flood_zone", "landslide", "storm_surge"] = "road_closure"
    coordinates: Coordinates
    radius_km: float = Field(..., gt=0.05, le=100.0)
    active: bool = True
    description: str
    is_simulated: bool = True
    data_source: Literal["scenario-sample", "manual-entry"] = "scenario-sample"


class WeatherObservation(BaseModel):
    location_name: str
    incident_id: Optional[str] = None
    coordinates: Coordinates
    observed_at: str
    last_successful_update: Optional[str] = None
    temperature_c: float
    precipitation_mm: float
    precipitation_probability_pct: Optional[int] = None
    wind_speed_kmh: float
    weather_code: int
    weather_summary: str
    hazards_detected: List[str] = Field(default_factory=list)
    risk_level: SeverityTier
    source: Literal["open-meteo-live", "open-meteo-cached", "deterministic-fallback"]
    is_live: bool
    is_cached: bool = False
    is_stale: bool = False
    confidence: float = Field(..., ge=0.0, le=1.0)
    advisory_note: str = (
        "Meteorological forecast observation only; does not confirm ground-level disaster impact."
    )


class GeocodedLocation(BaseModel):
    name: str
    admin1: str = ""
    country: str = ""
    display_name: str
    coordinates: Coordinates
    source: Literal["open-meteo-geocoding", "osm-nominatim", "cached"]
    is_cached: bool = False


class PublicDisasterFeedItem(BaseModel):
    id: str
    title: str
    category: str
    published_at: str
    coordinates: Optional[Coordinates] = None
    link: Optional[str] = None
    source: str
    is_live: bool


class DisasterFeedStatus(BaseModel):
    connected: bool
    source: str
    last_successful_update: Optional[str] = None
    is_stale: bool = False
    error: Optional[str] = None
    items: List[PublicDisasterFeedItem] = Field(default_factory=list)


class RouteAssessment(BaseModel):
    route_id: str
    origin_id: str
    origin_name: str
    destination_id: str
    destination_name: str
    distance_km: float
    duration_minutes: float
    geometry_latlon: List[Tuple[float, float]]
    intersects_hazard: bool = False
    intersecting_hazard_ids: List[str] = Field(default_factory=list)
    weather_risk: SeverityTier = SeverityTier.LOW
    detour_applied: bool = False
    source: Literal["osrm-public-demo", "osrm-cached", "deterministic-local-fallback"]
    is_estimated: bool = True
    confidence: float = Field(..., ge=0.0, le=1.0)
    safety_disclaimer: str = (
        "Estimated route only; does not reflect verified live road surface conditions."
    )


class DeliveryMilestone(BaseModel):
    status: DeliveryStatus
    timestamp: str
    note: str
    actor: str = "system"


class DeliveryProposal(BaseModel):
    id: str
    incident_id: str = ""
    source_warehouse_id: str
    source_warehouse_name: str
    destination_community_id: str
    destination_community_name: str
    vehicle_id: str
    vehicle_callsign: str
    supplies: SupplyBundle
    payload_weight_kg: float
    priority_score: float
    priority_tier: SeverityTier
    distance_km: float
    eta_minutes: float
    route_id: str
    route_source: str
    route_confidence: float
    weather_risk: SeverityTier = SeverityTier.LOW
    intersects_hazard: bool
    status: DeliveryStatus = DeliveryStatus.PENDING_APPROVAL
    rationale: str
    rejection_reason: Optional[str] = None
    failure_reason: Optional[str] = None
    milestones: List[DeliveryMilestone] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    is_simulated: bool = True


class StrategyMetrics(BaseModel):
    strategy_name: str
    total_distance_km: float
    fulfilled_demand_pct: float
    critical_priority_coverage_pct: float
    resource_utilisation_pct: float
    deliveries_count: int
    total_units_allocated: int
    water_fulfilled_pct: float
    food_fulfilled_pct: float
    medical_fulfilled_pct: float


class OptimisationComparison(BaseModel):
    baseline: StrategyMetrics
    optimised: StrategyMetrics
    distance_delta_km: float
    fulfilled_demand_delta_pct: float
    critical_coverage_delta_pct: float
    utilisation_delta_pct: float
    tradeoffs: List[str]
    assumptions: List[str]


class AgentExecutionReport(BaseModel):
    agent_id: str
    agent_name: str
    stage_code: str
    responsibility: str
    status: AgentStatus
    last_execution_time: str
    started_at: str
    completed_at: str
    duration_ms: float
    attempts: int = 1
    inputs_summary: Dict[str, Any]
    outputs_summary: Dict[str, Any]
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    data_sources_used: List[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: str
    explanation: str


class AgentTimelineEvent(BaseModel):
    event_id: str
    timestamp: str
    stage: str
    agent_id: str
    agent_name: str
    status: AgentStatus
    duration_ms: float
    summary: str


class OrchestrationRunTrace(BaseModel):
    run_id: str
    scenario_id: str
    triggered_by: str
    started_at: str
    completed_at: str
    duration_ms: float
    status: AgentStatus
    agents_executed: int
    proposals_generated: int
    verification_passed: bool
    summary: str


class OperationalBriefing(BaseModel):
    generated_at: str
    source: Literal["gemini-genai", "deterministic-template"]
    model_name: Optional[str] = None
    headline: str
    situation_summary: str
    tradeoffs_summary: str
    recommended_actions: List[str]
    prototype_notice: str = "SYSTEM ADVISORY: Simulated scenario data requires human authorisation and field safety verification before real-world dispatch."


class CriticalAlert(BaseModel):
    id: str
    severity: SeverityTier
    title: str
    detail: str
    source_agent: str
    timestamp: str


class AuditLogEntry(BaseModel):
    id: str
    timestamp: str
    actor: str
    action: str
    entity_type: str
    entity_id: str
    detail: str


class ScenarioSummary(BaseModel):
    id: str
    name: str
    region: str
    country: str
    incident_type: str
    description: str
    center: Coordinates
    is_simulated: bool = True


class RealtimeEvent(BaseModel):
    event_id: str
    sequence: int
    event_type: str
    timestamp: str
    payload: Dict[str, Any]
