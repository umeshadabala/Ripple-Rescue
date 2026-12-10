import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { setActiveDevRole } from "./api/client";
import { DeliveryPlanningScreen } from "./screens/DeliveryPlanningScreen";
import { LiveIncidentsScreen } from "./screens/LiveIncidentsScreen";
import { MOCK_DASHBOARD } from "./testFixtures";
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

describe("Ripple-Rescue Multi-Location & Real-Time UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    setActiveDevRole("controller");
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
    const searchInput = await screen.findByLabelText(/Search Any Global City/i);
    fireEvent.change(searchInput, { target: { value: "Chennai" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => {
      expect(screen.getByText("Chennai, Tamil Nadu, India")).toBeInTheDocument();
    });

    // Navigate to Resource Inventory, Fleet, Delivery Planning, and AI Agent Network
    fireEvent.click(screen.getByRole("button", { name: /Resource Inventory/i }));
    expect(await screen.findByText(/Warehouse Inventory & Stock Adjustment/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Fleet Operations/i }));
    expect(await screen.findByText(/Register New Response Vehicle/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Delivery Planning/i }));
    expect(await screen.findByText(/Delivery Milestones/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /AI Agent Network/i }));
    expect(
      await screen.findByText(/EmergencyOrchestrator 9-Agent Dependency Pipeline/i)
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

  it("switches RBAC operator role and sends X-Dev-Role header on subsequent API calls", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(MOCK_DASHBOARD),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await waitFor(() => {
      expect(screen.getByLabelText("Operator RBAC Role")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Operator RBAC Role"), {
      target: { value: "responder" },
    });
    expect(
      screen.getByText(/Switched operator RBAC header role to 'responder'/i)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Run 9-Agent Pipeline/i }));
    await waitFor(() => {
      const simCall = fetchMock.mock.calls.find(([u]) => String(u).includes("/api/simulation/run"));
      expect(simCall).toBeDefined();
      const opts = simCall?.[1] as RequestInit | undefined;
      expect((opts?.headers as Record<string, string>)?.["X-Dev-Role"]).toBe("responder");
    });
  });

  it("drafts and translates relief notices to Telugu with human verification notice", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes("/api/briefing/draft-notice")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              english_message: "Relief Notice for Bhavanipuram: 9000L drinking water ETA 34 min.",
              safety_note: "Confirm local road passability.",
              source: "deterministic-template",
            }),
        });
      }
      if (url.includes("/api/translate")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              original_text: "Relief Notice for Bhavanipuram: 9000L drinking water ETA 34 min.",
              translated_text: "[తెలుగు సూచన] సహాయక సమాచారం 9000L ETA 34 min.",
              source_language: "en",
              target_language: "te",
              language_name: "Telugu",
              preserved_numbers: ["9000", "34"],
              numbers_preserved_intact: true,
              provider: "deterministic-offline-preview",
              requires_human_review: true,
              review_notice: "Machine-generated translation: verify quantities before dispatch.",
            }),
        });
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <DeliveryPlanningScreen
        data={MOCK_DASHBOARD}
        busyAction={null}
        onApproveDelivery={vi.fn()}
        onRejectDelivery={vi.fn()}
        onAdvanceDeliveryStatus={vi.fn()}
        onToggleRoadClosure={vi.fn()}
        onAddRoadClosure={vi.fn()}
        onRecalculate={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Draft & Translate Notice/i }));
    await waitFor(() => {
      expect(screen.getByText(/తెలుగు సూచన/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Numbers intact: YES/i)).toBeInTheDocument();
    const verifyCheckbox = screen.getByRole("checkbox");
    fireEvent.click(verifyCheckbox);
    expect(verifyCheckbox).toBeChecked();
  });

  it("uploads an incident document via FormData and renders download link", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes("/api/documents") && init?.method === "POST") {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              document_id: "DOC-ABC123",
              incident_id: "INC-VJ-01",
              filename: "flood_report.txt",
              content_type: "text/plain",
              size_bytes: 2048,
              storage_backend: "local-private-vault",
              object_path: "incidents/INC-VJ-01/DOC-ABC123_flood_report.txt",
              signed_url: "/api/documents/DOC-ABC123/download",
              uploaded_by: "controller",
              uploaded_at: "2026-12-10T10:00:00Z",
              is_private: true,
            }),
        });
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ documents: [] }),
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <LiveIncidentsScreen
        data={MOCK_DASHBOARD}
        busyAction={null}
        onUpdateWeights={vi.fn()}
        onCreateIncident={vi.fn()}
        onUpdateIncident={vi.fn()}
        onCreateCommunity={vi.fn()}
      />
    );

    const fileInput = screen.getByLabelText("Upload incident document");
    const testFile = new File(["water level 4.2m"], "flood_report.txt", { type: "text/plain" });
    await userEvent.upload(fileInput, testFile);

    await waitFor(() => {
      expect(
        screen.getByText(/Stored 'flood_report\.txt' via local-private-vault\./i)
      ).toBeInTheDocument();
    });
    expect(screen.getByRole("link", { name: /Download/i })).toHaveAttribute(
      "href",
      "/api/documents/DOC-ABC123/download"
    );
  });

  it("paginates delivery proposals when exceeding page size", () => {
    const manyDeliveries = Array.from({ length: 7 }, (_, idx) => ({
      ...MOCK_DASHBOARD.deliveries[0],
      id: `PROP-00${idx + 1}`,
    }));
    const largeDashboard: DashboardResponse = {
      ...MOCK_DASHBOARD,
      deliveries: manyDeliveries,
    };

    render(
      <DeliveryPlanningScreen
        data={largeDashboard}
        busyAction={null}
        onApproveDelivery={vi.fn()}
        onRejectDelivery={vi.fn()}
        onAdvanceDeliveryStatus={vi.fn()}
        onToggleRoadClosure={vi.fn()}
        onAddRoadClosure={vi.fn()}
        onRecalculate={vi.fn()}
      />
    );

    expect(screen.getByText(/Page 1 of 2 \(7 records\)/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    expect(screen.getByText(/Page 2 of 2 \(7 records\)/i)).toBeInTheDocument();
  });
});
