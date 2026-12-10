export type SeverityTier = "CRITICAL" | "HIGH" | "MODERATE" | "LOW";
export type IncidentLifecycleStatus = "ACTIVE" | "MONITORING" | "RESOLVED";
export type VehicleStatus = "AVAILABLE" | "ASSIGNED" | "EN_ROUTE" | "UNAVAILABLE";
export type DeliveryStatus =
  | "PENDING_APPROVAL"
  | "APPROVED"
  | "REJECTED"
  | "DISPATCHED"
  | "IN_TRANSIT"
  | "DELIVERED"
  | "FAILED";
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

export interface EmergencyIncident {
  id: string;
  title: string;
  incident_type: string;
  location_name: string;
  region: string;
  country: string;
  coordinates: Coordinates;
  severity_score: number;
  affected_population: number;
  status: IncidentLifecycleStatus;
  notes: string;
  created_at: string;
  is_simulated: boolean;
  data_source: "scenario-sample" | "manual-entry";
}

export interface AffectedCommunity {
  id: string;
  incident_id: string;
  name: string;
  district: string;
  coordinates: Coordinates;
  population: number;
  severity_score: number;
  vulnerability_index: number;
  available_supplies: SupplyBundle;
  notes: string;
  is_simulated: boolean;
  data_source: "scenario-sample" | "manual-entry";
}

export interface IncidentExposureAssessment {
  incident_id: string;
  incident_title: string;
  location_name: string;
  base_severity: number;
  weather_risk: SeverityTier;
  weather_risk_multiplier: number;
  nearby_hazard_count: number;
  adjusted_severity: number;
  escalation_tier: SeverityTier;
  rationale: string;
}

export interface CommunityDemandAssessment {
  community_id: string;
  incident_id: string;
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
  region: string;
  country: string;
  coordinates: Coordinates;
  initial_stock: SupplyBundle;
  available_stock: SupplyBundle;
  reserved_stock: SupplyBundle;
  dispatched_stock: SupplyBundle;
  is_simulated: boolean;
  data_source: "scenario-sample" | "manual-entry";
}

export interface Vehicle {
  id: string;
  callsign: string;
  vehicle_type: string;
  driver_name: string;
  home_warehouse_id: string;
  coordinates: Coordinates;
  capacity_kg: number;
  status: VehicleStatus;
  assigned_delivery_id: string | null;
  breakdown_reason: string | null;
  is_simulated: boolean;
  tracking_mode: "simulated-position" | "depot-standby";
}

export interface HazardZone {
  id: string;
  name: string;
  hazard_type: "road_closure" | "flood_zone" | "landslide" | "storm_surge";
  coordinates: Coordinates;
  radius_km: number;
  active: boolean;
  description: string;
  is_simulated: boolean;
  data_source: "scenario-sample" | "manual-entry";
}

export interface WeatherObservation {
  location_name: string;
  incident_id: string | null;
  coordinates: Coordinates;
  observed_at: string;
  last_successful_update: string | null;
  temperature_c: number;
  precipitation_mm: number;
  precipitation_probability_pct: number | null;
  wind_speed_kmh: number;
  weather_code: number;
  weather_summary: string;
  hazards_detected: string[];
  risk_level: SeverityTier;
  source: "open-meteo-live" | "open-meteo-cached" | "deterministic-fallback";
  is_live: boolean;
  is_cached: boolean;
  is_stale: boolean;
  confidence: number;
  advisory_note: string;
}

export interface GeocodedLocation {
  name: string;
  admin1: string;
  country: string;
  display_name: string;
  coordinates: Coordinates;
  source: "open-meteo-geocoding" | "osm-nominatim" | "cached";
  is_cached: boolean;
}

export interface PublicDisasterFeedItem {
  id: string;
  title: string;
  category: string;
  published_at: string;
  coordinates: Coordinates | null;
  link: string | null;
  source: string;
  is_live: boolean;
}

export interface DisasterFeedStatus {
  connected: boolean;
  source: string;
  last_successful_update: string | null;
  is_stale: boolean;
  error: string | null;
  items: PublicDisasterFeedItem[];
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
  weather_risk: SeverityTier;
  detour_applied: boolean;
  source: "osrm-public-demo" | "osrm-cached" | "deterministic-local-fallback";
  is_estimated: boolean;
  confidence: number;
  safety_disclaimer: string;
}

export interface DeliveryMilestone {
  status: DeliveryStatus;
  timestamp: string;
  note: string;
  actor: string;
}

export interface DeliveryProposal {
  id: string;
  incident_id: string;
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
  weather_risk: SeverityTier;
  intersects_hazard: boolean;
  status: DeliveryStatus;
  rationale: string;
  rejection_reason: string | null;
  failure_reason: string | null;
  milestones: DeliveryMilestone[];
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
  last_execution_time: string;
  started_at: string;
  completed_at: string;
  duration_ms: number;
  attempts: number;
  inputs_summary: Record<string, unknown>;
  outputs_summary: Record<string, unknown>;
  errors: string[];
  warnings: string[];
  data_sources_used: string[];
  confidence: number;
  source: string;
  explanation: string;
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

export interface OrchestrationRunTrace {
  run_id: string;
  scenario_id: string;
  triggered_by: string;
  started_at: string;
  completed_at: string;
  duration_ms: number;
  status: AgentStatus;
  agents_executed: number;
  proposals_generated: number;
  verification_passed: boolean;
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

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string;
  detail: string;
}

export interface ScenarioSummary {
  id: string;
  name: string;
  region: string;
  country: string;
  incident_type: string;
  description: string;
  center: Coordinates;
  is_simulated: boolean;
}

export interface RealtimeEvent {
  event_id: string;
  sequence: number;
  event_type: string;
  timestamp: string;
  payload: Record<string, unknown>;
}

export interface DashboardKPIs {
  active_incidents: number;
  total_communities: number;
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
  active_scenario_id: string;
  active_scenario_name: string;
  available_scenarios: ScenarioSummary[];
  simulation_tick: number;
  last_run_at: string;
  pipeline_duration_ms: number;
  database_backend: string;
  persistence_notice: string;
  prototype_notice: string;
  kpis: DashboardKPIs;
  emergency_incidents: EmergencyIncident[];
  incident_assessments: IncidentExposureAssessment[];
  incidents: AffectedCommunity[];
  demand_assessments: CommunityDemandAssessment[];
  warehouses: Warehouse[];
  vehicles: Vehicle[];
  hazards: HazardZone[];
  weather: WeatherObservation[];
  disaster_feed: DisasterFeedStatus;
  routes: RouteAssessment[];
  deliveries: DeliveryProposal[];
  optimisation: OptimisationComparison;
  agents: AgentExecutionReport[];
  timeline: AgentTimelineEvent[];
  run_history: OrchestrationRunTrace[];
  alerts: CriticalAlert[];
  briefing: OperationalBriefing;
  audit_log: AuditLogEntry[];
  weights: DemandWeights;
}

export type UserRole = "admin" | "controller" | "warehouse_operator" | "responder";

export interface AuthUserResponse {
  uid: string;
  email: string | null;
  role: UserRole;
  auth_source: string;
  auth_required: boolean;
  allow_dev_role_headers: boolean;
}

export interface TranslateResponse {
  original_text: string;
  translated_text: string;
  source_language: string;
  target_language: string;
  language_name: string;
  preserved_numbers: string[];
  numbers_preserved_intact: boolean;
  provider: string;
  requires_human_review: boolean;
  review_notice: string;
}

export interface DraftNoticeResponse {
  english_message: string;
  safety_note: string;
  source: string;
}

export interface IncidentDocumentRecord {
  document_id: string;
  incident_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  storage_backend: "google-cloud-storage" | "local-private-vault";
  object_path: string;
  signed_url: string | null;
  uploaded_by: string;
  uploaded_at: string;
  is_private: boolean;
}

export interface GCPServiceStatusItem {
  service: string;
  status: string;
  mode: string;
  details: string;
}

export interface GCPStatusResponse {
  project_id_configured: boolean;
  persistence_backend: string;
  services: GCPServiceStatusItem[];
}
