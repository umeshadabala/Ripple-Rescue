import { render, waitFor } from "@testing-library/react";
import axe from "axe-core";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AgentNetworkScreen } from "./screens/AgentNetworkScreen";
import { CommandCentreScreen } from "./screens/CommandCentreScreen";
import { DeliveryPlanningScreen } from "./screens/DeliveryPlanningScreen";
import { FleetOperationsScreen } from "./screens/FleetOperationsScreen";
import { LiveIncidentsScreen } from "./screens/LiveIncidentsScreen";
import { ResourceInventoryScreen } from "./screens/ResourceInventoryScreen";
import { MOCK_DASHBOARD } from "./testFixtures";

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

async function expectZeroAxeViolations(container: HTMLElement) {
  const results = await axe.run(container, {
    rules: {
      // jsdom does not compute color contrast cleanly from stylesheet tokens; verify structural/ARIA/label rules
      "color-contrast": { enabled: false },
    },
  });
  expect(results.violations).toEqual([]);
}

describe("Automated Accessibility Audit (axe-core) across all 6 screens", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => Promise.resolve({ documents: [], items: [], total: 0 }),
      })
    );
  });

  it("CommandCentreScreen passes axe-core with zero violations", async () => {
    const { container } = render(
      <CommandCentreScreen
        data={MOCK_DASHBOARD}
        recentEvents={[]}
        busyAction={null}
        onApproveDelivery={vi.fn()}
        onRejectDelivery={vi.fn()}
        onAdvanceDeliveryStatus={vi.fn()}
        onSelectScreen={vi.fn()}
      />
    );
    await expectZeroAxeViolations(container);
  });

  it("LiveIncidentsScreen passes axe-core with zero violations", async () => {
    const { container } = render(
      <LiveIncidentsScreen
        data={MOCK_DASHBOARD}
        busyAction={null}
        onUpdateWeights={vi.fn()}
        onCreateIncident={vi.fn()}
        onUpdateIncident={vi.fn()}
        onCreateCommunity={vi.fn()}
      />
    );
    await expectZeroAxeViolations(container);
  });

  it("ResourceInventoryScreen passes axe-core with zero violations", async () => {
    const { container } = render(
      <ResourceInventoryScreen
        data={MOCK_DASHBOARD}
        busyAction={null}
        onCreateWarehouse={vi.fn()}
        onUpdateWarehouseStock={vi.fn()}
      />
    );
    await expectZeroAxeViolations(container);
  });

  it("FleetOperationsScreen passes axe-core with zero violations", async () => {
    const { container } = render(
      <FleetOperationsScreen
        data={MOCK_DASHBOARD}
        busyAction={null}
        onToggleBreakdown={vi.fn()}
        onCreateVehicle={vi.fn()}
      />
    );
    await expectZeroAxeViolations(container);
  });

  it("DeliveryPlanningScreen passes axe-core with zero violations", async () => {
    const { container } = render(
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
    await expectZeroAxeViolations(container);
  });

  it("AgentNetworkScreen passes axe-core with zero violations", async () => {
    const { container } = render(
      <AgentNetworkScreen data={MOCK_DASHBOARD} busyAction={null} onRunPipeline={vi.fn()} />
    );
    await waitFor(() => {
      expect(container.querySelector("section")).not.toBeNull();
    });
    await expectZeroAxeViolations(container);
  });
});
