"""Core domain models for Ripple-Rescue emergency logistics."""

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


class VehicleStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    ASSIGNED = "ASSIGNED"
    EN_ROUTE = "EN_ROUTE"
    UNAVAILABLE = "UNAVAILABLE"


class DeliveryStatus(str, Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    DISPATCHED = "DISPATCHED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"


VALID_DELIVERY_TRANSITIONS: Dict[DeliveryStatus, List[DeliveryStatus]] = {
    DeliveryStatus.PENDING_APPROVAL: [DeliveryStatus.APPROVED],
    DeliveryStatus.APPROVED: [DeliveryStatus.DISPATCHED],
    DeliveryStatus.DISPATCHED: [DeliveryStatus.IN_TRANSIT],
    DeliveryStatus.IN_TRANSIT: [DeliveryStatus.DELIVERED],
    DeliveryStatus.DELIVERED: [],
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
            data.get("severity_weight", 0.0)
            + data.get("vulnerability_weight", 0.0)
            + data.get("population_weight", 0.0)
            + v
        )
        if total <= 0:
            raise ValueError("At least one scoring weight must be greater than zero.")
        return v


class CommunityIncident(BaseModel):
    id: str
    name: str
    district: str = "Krishna / Vijayawada"
    coordinates: Coordinates
    population: int = Field(..., ge=0)
    severity_score: float = Field(..., ge=0.0, le=1.0)
    vulnerability_index: float = Field(..., ge=0.0, le=1.0)
    available_supplies: SupplyBundle
    incident_type: str = "Urban & Riverine Flood"
    status: str = "ACTIVE_RESPONSE"
    notes: str = ""
    is_simulated: bool = True


class CommunityDemandAssessment(BaseModel):
    community_id: str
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
    coordinates: Coordinates
    initial_stock: SupplyBundle
    available_stock: SupplyBundle
    reserved_stock: SupplyBundle = Field(default_factory=SupplyBundle)
    dispatched_stock: SupplyBundle = Field(default_factory=SupplyBundle)
    is_simulated: bool = True


class Vehicle(BaseModel):
    id: str
    callsign: str
    vehicle_type: str
    home_warehouse_id: str
    coordinates: Coordinates
    capacity_kg: float = Field(..., gt=0)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    assigned_delivery_id: Optional[str] = None
    breakdown_reason: Optional[str] = None
    is_simulated: bool = True


class HazardZone(BaseModel):
    id: str
    name: str
    hazard_type: Literal["road_closure", "flood_zone"] = "road_closure"
    coordinates: Coordinates
    radius_km: float = Field(..., gt=0.05, le=50.0)
    active: bool = True
    description: str
    is_simulated: bool = True


class WeatherObservation(BaseModel):
    location_name: str
    coordinates: Coordinates
    observed_at: str
    temperature_c: float
    precipitation_mm: float
    precipitation_probability_pct: Optional[int] = None
    wind_speed_kmh: float
    weather_code: int
    weather_summary: str
    risk_level: SeverityTier
    source: Literal["open-meteo-live", "deterministic-fallback"]
    is_live: bool
    confidence: float = Field(..., ge=0.0, le=1.0)
    advisory_note: str = (
        "Forecast observation only; does not confirm ground-level disaster conditions."
    )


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
    detour_applied: bool = False
    source: Literal["osrm-public-demo", "deterministic-local-fallback"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    safety_disclaimer: str = (
        "Advisory route only. OSRM routing does not guarantee flood-free or safe passage."
    )


class DeliveryProposal(BaseModel):
    id: str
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
    intersects_hazard: bool
    status: DeliveryStatus = DeliveryStatus.PENDING_APPROVAL
    rationale: str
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
    started_at: str
    completed_at: str
    duration_ms: float
    inputs_summary: Dict[str, Any]
    outputs_summary: Dict[str, Any]
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: str
    explanation: str
    warnings: List[str] = Field(default_factory=list)


class AgentTimelineEvent(BaseModel):
    event_id: str
    timestamp: str
    stage: str
    agent_id: str
    agent_name: str
    status: AgentStatus
    duration_ms: float
    summary: str


class OperationalBriefing(BaseModel):
    generated_at: str
    source: Literal["gemini-genai", "deterministic-template"]
    model_name: Optional[str] = None
    headline: str
    situation_summary: str
    tradeoffs_summary: str
    recommended_actions: List[str]
    prototype_notice: str = (
        "PROTOTYPE SIMULATION: Requires human authorisation and independent field safety verification before real-world use."
    )


class CriticalAlert(BaseModel):
    id: str
    severity: SeverityTier
    title: str
    detail: str
    source_agent: str
    timestamp: str
