import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "./App";
import type { DashboardResponse } from "./types/api";

// Mock react-leaflet cleanly in jsdom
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
}));

const MOCK_DASHBOARD: DashboardResponse = {
  simulation_tick: 1,
  last_run_at: "2026-12-10T07:00:00Z",
  pipeline_duration_ms: 142.5,
  persistence_notice: "In-memory demo state",
  prototype_notice: "Prototype only",
  kpis: {
    active_incidents: 3,
    affected_population: 14100,
    critical_shortages_units: 7000,
    available_vehicles: 4,
    total_vehicles: 5,
    delivery_completion_pct: 0,
    delivered_count: 0,
    total_proposals: 1,
    active_road_closures: 1,
  },
  incidents: [
    {
      id: "COMM-01",
      name: "Bhavanipuram Riverside Ward",
      district: "Vijayawada West",
      coordinates: { lat: 16.5194, lon: 80.5948 },
      population: 4800,
      severity_score: 0.92,
      vulnerability_index: 0.85,
      available_supplies: { water_liters: 400, food_packs: 150, medical_kits: 15 },
      incident_type: "Flood",
      status: "CRITICAL_RESPONSE",
      notes: "Low-lying ward",
      is_simulated: true,
    },
  ],
  demand_assessments: [
    {
      community_id: "COMM-01",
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
      coordinates: { lat: 16.5309, lon: 80.7968 },
      initial_stock: { water_liters: 16000, food_packs: 5200, medical_kits: 220 },
      available_stock: { water_liters: 16000, food_packs: 5200, medical_kits: 220 },
      reserved_stock: { water_liters: 0, food_packs: 0, medical_kits: 0 },
      dispatched_stock: { water_liters: 0, food_packs: 0, medical_kits: 0 },
      is_simulated: true,
    },
  ],
  vehicles: [
    {
      id: "VEH-03",
      callsign: "AP-16-RR-201",
      vehicle_type: "Tanker",
      home_warehouse_id: "WH-01",
      coordinates: { lat: 16.532, lon: 80.7955 },
      capacity_kg: 10000,
      status: "AVAILABLE",
      assigned_delivery_id: null,
      breakdown_reason: null,
      is_simulated: true,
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
    },
  ],
  weather: [
    {
      location_name: "Bhavanipuram Riverside Ward",
      coordinates: { lat: 16.5194, lon: 80.5948 },
      observed_at: "2026-12-10T07:00:00Z",
      temperature_c: 28.0,
      precipitation_mm: 8.5,
      precipitation_probability_pct: 80,
      wind_speed_kmh: 22.0,
      weather_code: 63,
      weather_summary: "Moderate rain",
      risk_level: "HIGH",
      source: "open-meteo-live",
      is_live: true,
      confidence: 0.92,
      advisory_note: "Forecast only",
    },
  ],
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
      detour_applied: false,
      source: "osrm-public-demo",
      confidence: 0.9,
      safety_disclaimer: "Advisory only",
    },
  ],
  deliveries: [
    {
      id: "PROP-001",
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
      intersects_hazard: false,
      status: "PENDING_APPROVAL",
      rationale: "Priority allocation",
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
      stage_code: "STG-02",
      responsibility: "Fetch Open-Meteo forecasts",
      status: "COMPLETED",
      started_at: "2026-12-10T07:00:00Z",
      completed_at: "2026-12-10T07:00:01Z",
      duration_ms: 42.1,
      inputs_summary: {},
      outputs_summary: {},
      confidence: 0.92,
      source: "open-meteo-live",
      explanation: "Live forecast retrieved.",
      warnings: [],
    },
  ],
  timeline: [
    {
      event_id: "EVT-1",
      timestamp: "2026-12-10T07:00:00Z",
      stage: "STG-01",
      agent_id: "ORCH",
      agent_name: "Incident Intake",
      status: "COMPLETED",
      duration_ms: 0.5,
      summary: "Ingested 3 incidents",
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
    prototype_notice: "Prototype only",
  },
  weights: {
    severity_weight: 0.4,
    vulnerability_weight: 0.25,
    population_weight: 0.15,
    deficit_weight: 0.2,
  },
};

describe("Ripple-Rescue App", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard KPIs, navigates screens, and triggers approval", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes("/approve")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              ...MOCK_DASHBOARD.deliveries[0],
              status: "APPROVED",
            }),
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

    // Map renders and textual summary toggle works
    expect(screen.getByTestId("leaflet-map")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Textual Summary/i }));
    expect(screen.getByText(/Gannavaram/i)).toBeInTheDocument();

    // Approve button triggers API call
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/deliveries/PROP-001/approve",
        expect.objectContaining({ method: "POST" })
      );
    });

    // Navigate to AI Agent Network screen
    fireEvent.click(screen.getByRole("button", { name: /AI Agent Network/i }));
    expect(
      screen.getByText(/EmergencyOrchestrator 10-Stage Dependency Pipeline/i)
    ).toBeInTheDocument();
  });
});
