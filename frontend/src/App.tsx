import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CloudRain,
  LayoutDashboard,
  Menu,
  Network,
  Package,
  Play,
  RotateCcw,
  Route,
  Truck,
  X,
} from "lucide-react";
import { apiClient } from "./api/client";
import type { DashboardResponse, DeliveryStatus, DemandWeights } from "./types/api";
import { CommandCentreScreen } from "./screens/CommandCentreScreen";
import { LiveIncidentsScreen } from "./screens/LiveIncidentsScreen";
import { ResourceInventoryScreen } from "./screens/ResourceInventoryScreen";
import { FleetOperationsScreen } from "./screens/FleetOperationsScreen";
import { DeliveryPlanningScreen } from "./screens/DeliveryPlanningScreen";
import { AgentNetworkScreen } from "./screens/AgentNetworkScreen";

type ScreenId =
  | "command"
  | "incidents"
  | "inventory"
  | "fleet"
  | "deliveries"
  | "agents";

const NAV_ITEMS: { id: ScreenId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "command", label: "Command Centre", icon: LayoutDashboard },
  { id: "incidents", label: "Live Incidents", icon: AlertTriangle },
  { id: "inventory", label: "Resource Inventory", icon: Package },
  { id: "fleet", label: "Fleet Operations", icon: Truck },
  { id: "deliveries", label: "Delivery Planning", icon: Route },
  { id: "agents", label: "AI Agent Network", icon: Network },
];

export function App() {
  const [activeScreen, setActiveScreen] = useState<ScreenId>("command");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await apiClient.getDashboard();
      setDashboard(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load operational state.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const runAction = async (
    actionKey: string,
    notice: string,
    fn: () => Promise<unknown>
  ) => {
    setBusyAction(actionKey);
    setErrorMsg(null);
    try {
      await fn();
      setStatusNotice(notice);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Operation failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunSimulation = () =>
    void runAction("simulate", "Orchestrator pipeline recalculated.", async () => {
      const next = await apiClient.runSimulation({ refresh_weather: false });
      setDashboard(next);
    });

  const handleRefreshWeather = () =>
    void runAction("weather", "Weather observations refreshed.", async () => {
      const next = await apiClient.runSimulation({ refresh_weather: true });
      setDashboard(next);
    });

  const handleResetScenario = () =>
    void runAction("reset", "Scenario reset to Vijayawada-Krishna baseline.", async () => {
      const next = await apiClient.resetScenario();
      setDashboard(next);
    });

  const handleApproveDelivery = (id: string) =>
    void runAction(`approve-${id}`, `Approved ${id} and reserved stock & vehicle.`, async () => {
      await apiClient.approveDelivery(id);
      const next = await apiClient.getDashboard();
      setDashboard(next);
    });

  const handleAdvanceStatus = (id: string, nextStatus: DeliveryStatus) =>
    void runAction(`status-${id}`, `Updated ${id} to ${nextStatus}.`, async () => {
      await apiClient.updateDeliveryStatus(id, nextStatus);
      const next = await apiClient.getDashboard();
      setDashboard(next);
    });

  const handleToggleBreakdown = (vehicleId: string) =>
    void runAction(`veh-${vehicleId}`, `Toggled availability for ${vehicleId} and recalculated.`, async () => {
      const next = await apiClient.toggleVehicleBreakdown(vehicleId);
      setDashboard(next);
    });

  const handleToggleClosure = (hazardId: string) =>
    void runAction(`hz-${hazardId}`, `Updated road closure ${hazardId} and re-evaluated routes.`, async () => {
      const next = await apiClient.toggleRoadClosure(hazardId);
      setDashboard(next);
    });

  const handleAddClosure = (
    name: string,
    lat: number,
    lon: number,
    radiusKm: number,
    reason: string
  ) =>
    void runAction("add-hz", `Added simulated road closure '${name}'.`, async () => {
      const next = await apiClient.addRoadClosure(name, { lat, lon }, radiusKm, reason);
      setDashboard(next);
    });

  const handleUpdateWeights = (weights: DemandWeights) =>
    void runAction("weights", "Updated Demand Agent scoring weights and recalculated.", async () => {
      const next = await apiClient.updateWeights(weights);
      setDashboard(next);
    });

  const currentNavLabel =
    NAV_ITEMS.find((item) => item.id === activeScreen)?.label ?? "Command Centre";

  return (
    <div className="min-h-screen lg:h-screen flex flex-col lg:flex-row bg-[#0B0E14] text-[#E2E8F0] lg:overflow-hidden">
      <a href="#main-workspace" className="skip-link">
        Skip to operational workspace
      </a>

      {/* Left Persistent Sidebar */}
      <aside
        className={`${
          mobileNavOpen ? "flex" : "hidden"
        } lg:flex flex-col w-full lg:w-56 bg-[#111622] border-b lg:border-b-0 lg:border-r border-[#232A3B] shrink-0 z-30`}
      >
        <div className="px-4 py-3 border-b border-[#232A3B] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded bg-[#EA580C] flex items-center justify-center font-mono font-bold text-xs text-white">
              RR
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-[#E2E8F0]">
                Ripple-Rescue
              </div>
              <div className="text-[10px] font-mono text-[#94A3B8] uppercase">
                VIJAYAWADA FLOOD SIM
              </div>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden p-1 text-[#94A3B8]"
            aria-label="Close navigation menu"
            onClick={() => setMobileNavOpen(false)}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav aria-label="Primary" className="p-2 space-y-1 flex-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeScreen === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => {
                  setActiveScreen(item.id);
                  setMobileNavOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded text-xs font-medium text-left transition-colors ${
                  active
                    ? "bg-[#161C2A] text-[#EA580C] font-semibold border-l-2 border-[#EA580C]"
                    : "text-[#94A3B8] hover:bg-[#161C2A]/60 hover:text-[#E2E8F0]"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#232A3B] space-y-2 text-[10px] font-mono">
          <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
            <div className="text-[#64748B] uppercase">Simulation State</div>
            <div className="text-[#E2E8F0] mt-0.5 tabular-nums">
              Tick #{dashboard?.simulation_tick ?? 0} &bull;{" "}
              {dashboard ? `${dashboard.pipeline_duration_ms.toFixed(0)} ms` : "--"}
            </div>
          </div>
          <div className="text-[#94A3B8] leading-snug">
            Prototype simulation only. No real emergency dispatch. Human authorisation required.
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 lg:overflow-hidden">
        {/* Top Operational Header */}
        <header className="px-4 py-2.5 bg-[#111622] border-b border-[#232A3B] flex flex-wrap items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden p-1.5 rounded bg-[#161C2A] border border-[#232A3B] text-[#E2E8F0]"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="w-4 h-4" />
            </button>
            <div>
              <h1 className="text-sm font-semibold text-[#E2E8F0] tracking-tight">
                {currentNavLabel}
              </h1>
              <p className="text-[11px] font-mono text-[#94A3B8]">
                Every second matters. Every resource counts.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleRefreshWeather}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded bg-[#161C2A] hover:bg-[#1E2638] disabled:opacity-50 border border-[#232A3B] text-xs font-medium text-[#E2E8F0] transition-colors"
            >
              <CloudRain className="w-3.5 h-3.5 text-[#38BDF8]" aria-hidden="true" />
              <span>{busyAction === "weather" ? "Refreshing..." : "Refresh Weather"}</span>
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleResetScenario}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded bg-[#161C2A] hover:bg-[#1E2638] disabled:opacity-50 border border-[#232A3B] text-xs font-medium text-[#E2E8F0] transition-colors"
            >
              <RotateCcw className="w-3.5 h-3.5 text-[#94A3B8]" aria-hidden="true" />
              <span>{busyAction === "reset" ? "Resetting..." : "Reset Scenario"}</span>
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleRunSimulation}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-xs font-semibold text-white transition-colors"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{busyAction === "simulate" ? "Running..." : "Run Simulation"}</span>
            </button>
          </div>
        </header>

        {/* Live Feedback Banners */}
        <div aria-live="polite" className="px-4 pt-2 empty:hidden space-y-2">
          {errorMsg && (
            <div
              role="alert"
              className="bg-[#DC2626]/15 border border-[#DC2626]/40 text-[#F87171] px-3 py-2 rounded text-xs flex items-center justify-between"
            >
              <span>{errorMsg}</span>
              <button
                type="button"
                onClick={() => setErrorMsg(null)}
                className="font-mono text-[11px] underline"
              >
                Dismiss
              </button>
            </div>
          )}
          {statusNotice && !errorMsg && (
            <div className="bg-[#16A34A]/15 border border-[#16A34A]/40 text-[#4ADE80] px-3 py-1.5 rounded text-xs flex items-center justify-between">
              <span>{statusNotice}</span>
              <button
                type="button"
                onClick={() => setStatusNotice(null)}
                className="font-mono text-[11px] underline"
              >
                Dismiss
              </button>
            </div>
          )}
        </div>

        {/* Main Scrollable Workspace */}
        <main
          id="main-workspace"
          tabIndex={-1}
          className="flex-1 overflow-y-auto p-4 space-y-4"
        >
          {loading && !dashboard ? (
            <div className="bg-[#111622] border border-[#232A3B] rounded p-8 text-center text-xs font-mono text-[#94A3B8]">
              Initializing Ripple-Rescue multi-agent orchestrator and scenario state...
            </div>
          ) : !dashboard ? (
            <div className="bg-[#111622] border border-[#232A3B] rounded p-8 text-center space-y-3">
              <p className="text-xs text-[#F87171]">
                Unable to load operational dashboard from backend API.
              </p>
              <button
                type="button"
                onClick={() => void loadDashboard()}
                className="px-3 py-1.5 rounded bg-[#EA580C] text-white text-xs font-semibold"
              >
                Retry Connection
              </button>
            </div>
          ) : (
            <>
              {activeScreen === "command" && (
                <CommandCentreScreen
                  data={dashboard}
                  busyAction={busyAction}
                  onApproveDelivery={handleApproveDelivery}
                  onAdvanceDeliveryStatus={handleAdvanceStatus}
                  onSelectScreen={(scr) => setActiveScreen(scr as ScreenId)}
                />
              )}
              {activeScreen === "incidents" && (
                <LiveIncidentsScreen
                  data={dashboard}
                  busyAction={busyAction}
                  onUpdateWeights={handleUpdateWeights}
                />
              )}
              {activeScreen === "inventory" && (
                <ResourceInventoryScreen data={dashboard} />
              )}
              {activeScreen === "fleet" && (
                <FleetOperationsScreen
                  data={dashboard}
                  busyAction={busyAction}
                  onToggleBreakdown={handleToggleBreakdown}
                />
              )}
              {activeScreen === "deliveries" && (
                <DeliveryPlanningScreen
                  data={dashboard}
                  busyAction={busyAction}
                  onApproveDelivery={handleApproveDelivery}
                  onAdvanceDeliveryStatus={handleAdvanceStatus}
                  onToggleRoadClosure={handleToggleClosure}
                  onAddRoadClosure={handleAddClosure}
                  onRecalculate={handleRunSimulation}
                />
              )}
              {activeScreen === "agents" && (
                <AgentNetworkScreen
                  data={dashboard}
                  busyAction={busyAction}
                  onRunPipeline={handleRunSimulation}
                />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
