export type SeverityTier = "CRITICAL" | "HIGH" | "MODERATE" | "LOW";
export type VehicleStatus = "AVAILABLE" | "ASSIGNED" | "EN_ROUTE" | "UNAVAILABLE";
export type DeliveryStatus =
  | "PENDING_APPROVAL"
  | "APPROVED"
  | "DISPATCHED"
  | "IN_TRANSIT"
  | "DELIVERED";
export type AgentStatus = "IDLE" | "RUNNING" | "COMPLETED" | "DEGRADED" | "FAILED";

export interface Coordinates {
  lat: number;
  lon: number;
}

export interface SupplyBundle {
  water_liters: number;
  food_packs: number;
  medical_kits: number;
}

export interface DemandWeights {
  severity_weight: number;
  vulnerability_weight: number;
  population_weight: number;
  deficit_weight: number;
}

export interface CommunityIncident {
  id: string;
  name: string;
  district: string;
  coordinates: Coordinates;
  population: number;
  severity_score: number;
  vulnerability_index: number;
  available_supplies: SupplyBundle;
  incident_type: string;
  status: string;
  notes: string;
  is_simulated: boolean;
}

export interface CommunityDemandAssessment {
  community_id: string;
  community_name: string;
  population: number;
  severity_score: number;
  vulnerability_index: number;
  priority_score: number;
  priority_tier: SeverityTier;
  gross_requirement: SupplyBundle;
  available_supplies: SupplyBundle;
  net_deficit: SupplyBundle;
  priority_explanation: string;
}

export interface Warehouse {
  id: string;
  name: string;
  coordinates: Coordinates;
  initial_stock: SupplyBundle;
  available_stock: SupplyBundle;
  reserved_stock: SupplyBundle;
  dispatched_stock: SupplyBundle;
  is_simulated: boolean;
}

export interface Vehicle {
  id: string;
  callsign: string;
  vehicle_type: string;
  home_warehouse_id: string;
  coordinates: Coordinates;
  capacity_kg: number;
  status: VehicleStatus;
  assigned_delivery_id: string | null;
  breakdown_reason: string | null;
  is_simulated: boolean;
}

export interface HazardZone {
  id: string;
  name: string;
  hazard_type: "road_closure" | "flood_zone";
  coordinates: Coordinates;
  radius_km: number;
  active: boolean;
  description: string;
  is_simulated: boolean;
}

export interface WeatherObservation {
  location_name: string;
  coordinates: Coordinates;
  observed_at: string;
  temperature_c: number;
  precipitation_mm: number;
  precipitation_probability_pct: number | null;
  wind_speed_kmh: number;
  weather_code: number;
  weather_summary: string;
  risk_level: SeverityTier;
  source: "open-meteo-live" | "deterministic-fallback";
  is_live: boolean;
  confidence: number;
  advisory_note: string;
}

export interface RouteAssessment {
  route_id: string;
  origin_id: string;
  origin_name: string;
  destination_id: string;
  destination_name: string;
  distance_km: number;
  duration_minutes: number;
  geometry_latlon: [number, number][];
  intersects_hazard: boolean;
  intersecting_hazard_ids: string[];
  detour_applied: boolean;
  source: "osrm-public-demo" | "deterministic-local-fallback";
  confidence: number;
  safety_disclaimer: string;
}

export interface DeliveryProposal {
  id: string;
  source_warehouse_id: string;
  source_warehouse_name: string;
  destination_community_id: string;
  destination_community_name: string;
  vehicle_id: string;
  vehicle_callsign: string;
  supplies: SupplyBundle;
  payload_weight_kg: number;
  priority_score: number;
  priority_tier: SeverityTier;
  distance_km: number;
  eta_minutes: number;
  route_id: string;
  route_source: string;
  route_confidence: number;
  intersects_hazard: boolean;
  status: DeliveryStatus;
  rationale: string;
  created_at: string;
  updated_at: string;
  is_simulated: boolean;
}

export interface StrategyMetrics {
  strategy_name: string;
  total_distance_km: number;
  fulfilled_demand_pct: number;
  critical_priority_coverage_pct: number;
  resource_utilisation_pct: number;
  deliveries_count: number;
  total_units_allocated: number;
  water_fulfilled_pct: number;
  food_fulfilled_pct: number;
  medical_fulfilled_pct: number;
}

export interface OptimisationComparison {
  baseline: StrategyMetrics;
  optimised: StrategyMetrics;
  distance_delta_km: number;
  fulfilled_demand_delta_pct: number;
  critical_coverage_delta_pct: number;
  utilisation_delta_pct: number;
  tradeoffs: string[];
  assumptions: string[];
}

export interface AgentExecutionReport {
  agent_id: string;
  agent_name: string;
  stage_code: string;
  responsibility: string;
  status: AgentStatus;
  started_at: string;
  completed_at: string;
  duration_ms: number;
  inputs_summary: Record<string, unknown>;
  outputs_summary: Record<string, unknown>;
  confidence: number;
  source: string;
  explanation: string;
  warnings: string[];
}

export interface AgentTimelineEvent {
  event_id: string;
  timestamp: string;
  stage: string;
  agent_id: string;
  agent_name: string;
  status: AgentStatus;
  duration_ms: number;
  summary: string;
}

export interface OperationalBriefing {
  generated_at: string;
  source: "gemini-genai" | "deterministic-template";
  model_name: string | null;
  headline: string;
  situation_summary: string;
  tradeoffs_summary: string;
  recommended_actions: string[];
  prototype_notice: string;
}

export interface CriticalAlert {
  id: string;
  severity: SeverityTier;
  title: string;
  detail: string;
  source_agent: string;
  timestamp: string;
}

export interface DashboardKPIs {
  active_incidents: number;
  affected_population: number;
  critical_shortages_units: number;
  available_vehicles: number;
  total_vehicles: number;
  delivery_completion_pct: number;
  delivered_count: number;
  total_proposals: number;
  active_road_closures: number;
}

export interface DashboardResponse {
  simulation_tick: number;
  last_run_at: string;
  pipeline_duration_ms: number;
  persistence_notice: string;
  prototype_notice: string;
  kpis: DashboardKPIs;
  incidents: CommunityIncident[];
  demand_assessments: CommunityDemandAssessment[];
  warehouses: Warehouse[];
  vehicles: Vehicle[];
  hazards: HazardZone[];
  weather: WeatherObservation[];
  routes: RouteAssessment[];
  deliveries: DeliveryProposal[];
  optimisation: OptimisationComparison;
  agents: AgentExecutionReport[];
  timeline: AgentTimelineEvent[];
  alerts: CriticalAlert[];
  briefing: OperationalBriefing;
  weights: DemandWeights;
}
