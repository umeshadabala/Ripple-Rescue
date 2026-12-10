import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import type { DashboardResponse } from "./types/api";

vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="leaflet-map">{children}</div>
  ),
  TileLayer: () => <div data-testid="osm-tiles" />,
  Circle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  CircleMarker: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Marker: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Polyline: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  useMap: () => ({ fitBounds: vi.fn(), setView: vi.fn() }),
}));

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  close = vi.fn();

  constructor(_url: string) {
    MockWebSocket.instances.push(this);
    setTimeout(() => {
      this.onopen?.();
    }, 0);
  }
}

const MOCK_DASHBOARD: DashboardResponse = {
  active_scenario_id: "vijayawada-flood",
  active_scenario_name: "Vijayawada-Krishna Riverine Flood",
  available_scenarios: [
    {
      id: "vijayawada-flood",
      name: "Vijayawada-Krishna Riverine Flood",
      region: "Andhra Pradesh",
      country: "India",
      incident_type: "Monsoon Flood",
      description: "Test scenario",
      center: { lat: 16.51, lon: 80.64 },
      is_simulated: true,
    },
    {
      id: "manila-typhoon",
      name: "Metro Manila & Marikina Typhoon Surge",
      region: "NCR",
      country: "Philippines",
      incident_type: "Typhoon",
      description: "International scenario",
      center: { lat: 14.61, lon: 121.07 },
      is_simulated: true,
    },
  ],
  simulation_tick: 1,
  last_run_at: "2026-12-10T07:00:00Z",
  pipeline_duration_ms: 142.5,
  database_backend: "sqlite-persistent-local",
  persistence_notice: "SQLite local persistence",
  prototype_notice: "Sample advisory",
  kpis: {
    active_incidents: 2,
    total_communities: 3,
    affected_population: 14100,
    critical_shortages_units: 7000,
    available_vehicles: 4,
    total_vehicles: 5,
    delivery_completion_pct: 0,
    delivered_count: 0,
    total_proposals: 1,
    active_road_closures: 1,
  },
  emergency_incidents: [
    {
      id: "INC-VJ-01",
      title: "Krishna Riverbank Flood",
      incident_type: "Flood",
      location_name: "Bhavanipuram",
      region: "Andhra Pradesh",
      country: "India",
      coordinates: { lat: 16.535, lon: 80.575 },
      severity_score: 0.9,
      affected_population: 7900,
      status: "ACTIVE",
      notes: "Simulated breach",
      created_at: "2026-12-10T07:00:00Z",
      is_simulated: true,
      data_source: "scenario-sample",
    },
  ],
  incident_assessments: [
    {
      incident_id: "INC-VJ-01",
      incident_title: "Krishna Riverbank Flood",
      location_name: "Bhavanipuram",
      base_severity: 0.9,
      weather_risk: "HIGH",
      weather_risk_multiplier: 1.12,
      nearby_hazard_count: 1,
      adjusted_severity: 1.0,
      escalation_tier: "CRITICAL",
      rationale: "High rain exposure",
    },
  ],
  incidents: [
    {
      id: "COMM-01",
      incident_id: "INC-VJ-01",
      name: "Bhavanipuram Riverside Ward",
      district: "Vijayawada West",
      coordinates: { lat: 16.5194, lon: 80.5948 },
      population: 4800,
      severity_score: 0.92,
      vulnerability_index: 0.85,
      available_supplies: { water_liters: 400, food_packs: 150, medical_kits: 15 },
      notes: "Low-lying ward",
      is_simulated: true,
      data_source: "scenario-sample",
    },
  ],
  demand_assessments: [
    {
      community_id: "COMM-01",
      incident_id: "INC-VJ-01",
      community_name: "Bhavanipuram Riverside Ward",
      population: 4800,
      severity_score: 0.92,
      vulnerability_index: 0.85,
      priority_score: 88.4,
      priority_tier: "CRITICAL",
      gross_requirement: { water_liters: 14400, food_packs: 4800, medical_kits: 240 },
      available_supplies: { water_liters: 400, food_packs: 150, medical_kits: 15 },
      net_deficit: { water_liters: 14000, food_packs: 4650, medical_kits: 225 },
      priority_explanation: "High severity riverbank zone",
    },
  ],
  warehouses: [
    {
      id: "WH-01",
      name: "Gannavaram Regional Relief Hub",
      region: "Andhra Pradesh",
      country: "India",
      coordinates: { lat: 16.5309, lon: 80.7968 },
      initial_stock: { water_liters: 16000, food_packs: 5200, medical_kits: 220 },
      available_stock: { water_liters: 16000, food_packs: 5200, medical_kits: 220 },
      reserved_stock: { water_liters: 0, food_packs: 0, medical_kits: 0 },
      dispatched_stock: { water_liters: 0, food_packs: 0, medical_kits: 0 },
      is_simulated: true,
      data_source: "scenario-sample",
    },
  ],
  vehicles: [
    {
      id: "VEH-03",
      callsign: "AP-16-RR-201",
      vehicle_type: "Tanker",
      driver_name: "K. Kumar",
      home_warehouse_id: "WH-01",
      coordinates: { lat: 16.532, lon: 80.7955 },
      capacity_kg: 10000,
      status: "AVAILABLE",
      assigned_delivery_id: null,
      breakdown_reason: null,
      is_simulated: true,
      tracking_mode: "depot-standby",
    },
  ],
  hazards: [
    {
      id: "HZ-01",
      name: "Prakasham Barrage Closure",
      hazard_type: "road_closure",
      coordinates: { lat: 16.498, lon: 80.596 },
      radius_km: 1.25,
      active: true,
      description: "Simulated closure",
      is_simulated: true,
      data_source: "scenario-sample",
    },
  ],
  weather: [
    {
      location_name: "Bhavanipuram Riverside Ward",
      incident_id: "INC-VJ-01",
      coordinates: { lat: 16.5194, lon: 80.5948 },
      observed_at: "2026-12-10T07:00:00Z",
      last_successful_update: "2026-12-10T07:00:00Z",
      temperature_c: 28.0,
      precipitation_mm: 8.5,
      precipitation_probability_pct: 80,
      wind_speed_kmh: 22.0,
      weather_code: 63,
      weather_summary: "Moderate rain",
      hazards_detected: ["Moderate-to-Heavy Rain"],
      risk_level: "HIGH",
      source: "open-meteo-live",
      is_live: true,
      is_cached: false,
      is_stale: false,
      confidence: 0.92,
      advisory_note: "Forecast only",
    },
  ],
  disaster_feed: {
    connected: true,
    source: "NASA EONET v3",
    last_successful_update: "2026-12-10T07:00:00Z",
    is_stale: false,
    error: null,
    items: [
      {
        id: "EONET-1",
        title: "Tropical Storm Track",
        category: "Severe Storms",
        published_at: "2026-12-10T06:00:00Z",
        coordinates: { lat: 15.0, lon: 82.0 },
        link: null,
        source: "NASA EONET v3",
        is_live: true,
      },
    ],
  },
  routes: [
    {
      route_id: "RTE-WH-01-COMM-01",
      origin_id: "WH-01",
      origin_name: "Gannavaram",
      destination_id: "COMM-01",
      destination_name: "Bhavanipuram",
      distance_km: 24.5,
      duration_minutes: 34.0,
      geometry_latlon: [
        [16.5309, 80.7968],
        [16.5194, 80.5948],
      ],
      intersects_hazard: false,
      intersecting_hazard_ids: [],
      weather_risk: "HIGH",
      detour_applied: false,
      source: "osrm-public-demo",
      is_estimated: true,
      confidence: 0.9,
      safety_disclaimer: "Advisory only",
    },
  ],
  deliveries: [
    {
      id: "PROP-001",
      incident_id: "INC-VJ-01",
      source_warehouse_id: "WH-01",
      source_warehouse_name: "Gannavaram Regional Relief Hub",
      destination_community_id: "COMM-01",
      destination_community_name: "Bhavanipuram Riverside Ward",
      vehicle_id: "VEH-03",
      vehicle_callsign: "AP-16-RR-201",
      supplies: { water_liters: 9000, food_packs: 200, medical_kits: 220 },
      payload_weight_kg: 9900,
      priority_score: 88.4,
      priority_tier: "CRITICAL",
      distance_km: 24.5,
      eta_minutes: 34.0,
      route_id: "RTE-WH-01-COMM-01",
      route_source: "osrm-public-demo",
      route_confidence: 0.9,
      weather_risk: "HIGH",
      intersects_hazard: false,
      status: "PENDING_APPROVAL",
      rationale: "Priority allocation",
      rejection_reason: null,
      failure_reason: null,
      milestones: [
        {
          status: "PENDING_APPROVAL",
          timestamp: "2026-12-10T07:00:00Z",
          note: "Proposal generated",
          actor: "orchestrator",
        },
      ],
      created_at: "2026-12-10T07:00:00Z",
      updated_at: "2026-12-10T07:00:00Z",
      is_simulated: true,
    },
  ],
  optimisation: {
    baseline: {
      strategy_name: "Nearest-Warehouse Baseline",
      total_distance_km: 28.0,
      fulfilled_demand_pct: 52.0,
      critical_priority_coverage_pct: 55.0,
      resource_utilisation_pct: 70.0,
      deliveries_count: 1,
      total_units_allocated: 8000,
      water_fulfilled_pct: 50.0,
      food_fulfilled_pct: 55.0,
      medical_fulfilled_pct: 60.0,
    },
    optimised: {
      strategy_name: "Constrained Priority Optimiser",
      total_distance_km: 24.5,
      fulfilled_demand_pct: 68.0,
      critical_priority_coverage_pct: 84.0,
      resource_utilisation_pct: 99.0,
      deliveries_count: 1,
      total_units_allocated: 9420,
      water_fulfilled_pct: 64.0,
      food_fulfilled_pct: 4.3,
      medical_fulfilled_pct: 97.8,
    },
    distance_delta_km: -3.5,
    fulfilled_demand_delta_pct: 16.0,
    critical_coverage_delta_pct: 29.0,
    utilisation_delta_pct: 29.0,
    tradeoffs: ["Prioritized medical kits and drinking water."],
    assumptions: ["1L water = 1kg"],
  },
  agents: [
    {
      agent_id: "AGT-01",
      agent_name: "Weather Intelligence",
      stage_code: "STG-01",
      responsibility: "Fetch Open-Meteo forecasts",
      status: "COMPLETED",
      last_execution_time: "2026-12-10T07:00:01Z",
      started_at: "2026-12-10T07:00:00Z",
      completed_at: "2026-12-10T07:00:01Z",
      duration_ms: 42.1,
      attempts: 1,
      inputs_summary: {},
      outputs_summary: {},
      errors: [],
      warnings: [],
      data_sources_used: ["open-meteo-live"],
      confidence: 0.92,
      source: "open-meteo-live",
      explanation: "Live forecast retrieved.",
    },
  ],
  timeline: [
    {
      event_id: "EVT-1",
      timestamp: "2026-12-10T07:00:01Z",
      stage: "STG-01",
      agent_id: "AGT-01",
      agent_name: "Weather Intelligence",
      status: "COMPLETED",
      duration_ms: 42.1,
      summary: "Live forecast retrieved",
    },
  ],
  run_history: [
    {
      run_id: "RUN-1",
      scenario_id: "vijayawada-flood",
      triggered_by: "startup",
      started_at: "2026-12-10T07:00:00Z",
      completed_at: "2026-12-10T07:00:01Z",
      duration_ms: 142.5,
      status: "COMPLETED",
      agents_executed: 9,
      proposals_generated: 1,
      verification_passed: true,
      summary: "Executed 9 agents cleanly.",
    },
  ],
  alerts: [
    {
      id: "ALT-1",
      severity: "CRITICAL",
      title: "Prakasham Barrage Closure",
      detail: "Route obstructed",
      source_agent: "Route Intelligence",
      timestamp: "2026-12-10T07:00:00Z",
    },
  ],
  briefing: {
    generated_at: "2026-12-10T07:00:00Z",
    source: "deterministic-template",
    model_name: null,
    headline: "Vijayawada Flood Briefing",
    situation_summary: "1 proposal staged.",
    tradeoffs_summary: "Medical prioritized.",
    recommended_actions: ["Approve PROP-001"],
    prototype_notice: "Sample advisory",
  },
  audit_log: [
    {
      id: "AUD-1",
      timestamp: "2026-12-10T07:00:00Z",
      actor: "system",
      action: "scenario.seeded",
      entity_type: "scenario",
      entity_id: "vijayawada-flood",
      detail: "Initial seed",
    },
  ],
  weights: {
    severity_weight: 0.4,
    vulnerability_weight: 0.25,
    population_weight: 0.15,
    deficit_weight: 0.2,
  },
};

describe("Ripple-Rescue Multi-Location & Real-Time UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
  });

  it("renders dashboard, switches regions, approves deliveries, and receives WS events", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes("/api/scenarios/switch")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              ...MOCK_DASHBOARD,
              active_scenario_id: "manila-typhoon",
              active_scenario_name: "Metro Manila & Marikina Typhoon Surge",
            }),
        });
      }
      if (url.includes("/api/geocode")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              query: "Chennai",
              results: [
                {
                  name: "Chennai",
                  admin1: "Tamil Nadu",
                  country: "India",
                  display_name: "Chennai, Tamil Nadu, India",
                  coordinates: { lat: 13.0827, lon: 80.2707 },
                  source: "open-meteo-geocoding",
                  is_cached: false,
                },
              ],
              error: null,
            }),
        });
      }
      if (url.includes("/approve")) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ ...MOCK_DASHBOARD.deliveries[0], status: "APPROVED" }),
        });
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(MOCK_DASHBOARD),
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("14,100")).toBeInTheDocument();
    });

    // Map layer filter toggle and accessible textual summary toggle
    expect(screen.getByTestId("leaflet-map")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Layers/i }));
    expect(screen.getByText(/Public EONET Feed/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Textual Summary/i }));
    expect(screen.getByText(/Gannavaram/i)).toBeInTheDocument();

    // Real-time WebSocket message triggers live agent banner & deduplicates repeated event_id
    const ws = MockWebSocket.instances[0];
    expect(ws).toBeDefined();
    act(() => {
      ws.onmessage?.({
        data: JSON.stringify({
          event_id: "EVT-0001",
          sequence: 1,
          event_type: "agent.progress",
          timestamp: "2026-12-10T07:05:00Z",
          payload: { agent_name: "Demand Forecasting", status: "COMPLETED" },
        }),
      });
      ws.onmessage?.({
        data: JSON.stringify({
          event_id: "EVT-0001",
          sequence: 1,
          event_type: "agent.progress",
          timestamp: "2026-12-10T07:05:00Z",
          payload: { agent_name: "Demand Forecasting", status: "COMPLETED" },
        }),
      });
    });
    await waitFor(() => {
      expect(
        screen.getByText(/Live Orchestrator: Demand Forecasting: COMPLETED/i)
      ).toBeInTheDocument();
    });

    // Switch region via header selector
    fireEvent.change(screen.getByLabelText("Active Operational Region Scenario"), {
      target: { value: "manila-typhoon" },
    });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/scenarios/switch",
        expect.objectContaining({ method: "POST" })
      );
    });

    // Approve delivery
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/deliveries/PROP-001/approve",
        expect.objectContaining({ method: "POST" })
      );
    });

    // Navigate to Live Incidents & test global geocoding search
    fireEvent.click(screen.getByRole("button", { name: /Live Incidents/i }));
    const searchInput = screen.getByLabelText(/Search Any Global City/i);
    fireEvent.change(searchInput, { target: { value: "Chennai" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => {
      expect(screen.getByText("Chennai, Tamil Nadu, India")).toBeInTheDocument();
    });

    // Navigate to Resource Inventory, Fleet, Delivery Planning, and AI Agent Network
    fireEvent.click(screen.getByRole("button", { name: /Resource Inventory/i }));
    expect(screen.getByText(/Warehouse Inventory & Stock Adjustment/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Fleet Operations/i }));
    expect(screen.getByText(/Register New Response Vehicle/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Delivery Planning/i }));
    expect(screen.getByText(/Delivery Milestones/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /AI Agent Network/i }));
    expect(
      screen.getByText(/EmergencyOrchestrator 9-Agent Dependency Pipeline/i)
    ).toBeInTheDocument();
  });

  it("handles API failure gracefully with retry button", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: () => Promise.resolve({ detail: "Service temporarily unavailable" }),
      })
    );

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Service temporarily unavailable/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Retry Connection/i })).toBeInTheDocument();
  });
});
