import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Globe,
  PackageX,
  Radio,
  Truck,
  Users,
} from "lucide-react";
import type { DashboardResponse, DeliveryStatus, RealtimeEvent } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";
import { TacticalMap } from "../components/TacticalMap";

interface CommandCentreScreenProps {
  data: DashboardResponse;
  recentEvents: RealtimeEvent[];
  busyAction: string | null;
  onApproveDelivery: (id: string) => void;
  onRejectDelivery: (id: string) => void;
  onAdvanceDeliveryStatus: (id: string, nextStatus: DeliveryStatus) => void;
  onSelectScreen: (screen: string) => void;
}

const NEXT_STATUS: Partial<Record<DeliveryStatus, DeliveryStatus>> = {
  APPROVED: "DISPATCHED",
  DISPATCHED: "IN_TRANSIT",
  IN_TRANSIT: "DELIVERED",
};

export function CommandCentreScreen({
  data,
  recentEvents,
  busyAction,
  onApproveDelivery,
  onRejectDelivery,
  onAdvanceDeliveryStatus,
  onSelectScreen,
}: CommandCentreScreenProps) {
  const { kpis, agents, alerts, deliveries, optimisation, disaster_feed } = data;

  return (
    <div className="space-y-4">
      {/* 5 KPI Summary Strip */}
      <section
        aria-label="Operational KPIs"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3"
      >
        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="flex items-center justify-between text-[11px] font-mono uppercase text-[#94A3B8]">
            <span>Active Incidents</span>
            <AlertTriangle className="w-3.5 h-3.5 text-[#DC2626]" aria-hidden="true" />
          </div>
          <div className="mt-2 text-2xl font-mono font-bold tabular-nums text-[#E2E8F0]">
            {kpis.active_incidents}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-[#94A3B8]">
            {kpis.total_communities} sectors &bull; {kpis.active_road_closures} closure(s)
          </div>
        </div>

        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="flex items-center justify-between text-[11px] font-mono uppercase text-[#94A3B8]">
            <span>Affected Population</span>
            <Users className="w-3.5 h-3.5 text-[#38BDF8]" aria-hidden="true" />
          </div>
          <div className="mt-2 text-2xl font-mono font-bold tabular-nums text-[#E2E8F0]">
            {kpis.affected_population.toLocaleString()}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-[#94A3B8] truncate">
            {data.active_scenario_name}
          </div>
        </div>

        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="flex items-center justify-between text-[11px] font-mono uppercase text-[#94A3B8]">
            <span>Supply Shortages</span>
            <PackageX className="w-3.5 h-3.5 text-[#D97706]" aria-hidden="true" />
          </div>
          <div className="mt-2 text-2xl font-mono font-bold tabular-nums text-[#E2E8F0]">
            {kpis.critical_shortages_units.toLocaleString()}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-[#D97706]">
            Net water + medical deficit
          </div>
        </div>

        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="flex items-center justify-between text-[11px] font-mono uppercase text-[#94A3B8]">
            <span>Available Vehicles</span>
            <Truck className="w-3.5 h-3.5 text-[#EA580C]" aria-hidden="true" />
          </div>
          <div className="mt-2 text-2xl font-mono font-bold tabular-nums text-[#E2E8F0]">
            {kpis.available_vehicles} / {kpis.total_vehicles}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-[#94A3B8]">Ready in fleet pool</div>
        </div>

        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="flex items-center justify-between text-[11px] font-mono uppercase text-[#94A3B8]">
            <span>Delivery Completion</span>
            <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
          </div>
          <div className="mt-2 text-2xl font-mono font-bold tabular-nums text-[#E2E8F0]">
            {kpis.delivery_completion_pct.toFixed(1)}%
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-[#4ADE80]">
            {kpis.delivered_count} / {kpis.total_proposals} completed
          </div>
        </div>
      </section>

      {/* Center Map + Right Agent Activity, Critical Alerts & Public Disaster Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-8 space-y-4">
          <TacticalMap
            scenarioName={data.active_scenario_name}
            emergencyIncidents={data.emergency_incidents}
            incidents={data.incidents}
            assessments={data.demand_assessments}
            warehouses={data.warehouses}
            vehicles={data.vehicles}
            hazards={data.hazards}
            routes={data.routes}
            deliveries={data.deliveries}
            disasterFeed={disaster_feed}
          />

          {/* Public Authoritative Disaster Feed Status */}
          <section
            aria-label="Authoritative Public Disaster Feed"
            className="bg-[#111622] border border-[#232A3B] rounded p-3 space-y-2"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Globe className="w-3.5 h-3.5 text-[#38BDF8]" aria-hidden="true" />
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                  {disaster_feed.source}
                </h2>
              </div>
              <StatusBadge value={disaster_feed.connected ? "COMPLETED" : "DEGRADED"} />
            </div>
            {disaster_feed.error ? (
              <p className="text-[11px] font-mono text-[#FBBF24]">{disaster_feed.error}</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5 text-[11px]">
                {disaster_feed.items.slice(0, 4).map((ev) => (
                  <div
                    key={ev.id}
                    className="bg-[#0F131C] border border-[#232A3B] rounded px-2.5 py-1.5 flex items-center justify-between gap-2"
                  >
                    <span className="text-[#E2E8F0] truncate">{ev.title}</span>
                    <span className="font-mono text-[10px] text-[#38BDF8] shrink-0">
                      {ev.category}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <div className="xl:col-span-4 flex flex-col gap-4">
          {/* 9 Specialist Agents Summary */}
          <section
            aria-label="Nine Specialist Agents Status"
            className="bg-[#111622] border border-[#232A3B] rounded flex flex-col"
          >
            <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                  9-Agent Network
                </h2>
              </div>
              <button
                type="button"
                onClick={() => onSelectScreen("agents")}
                className="text-[11px] font-mono text-[#EA580C] hover:underline"
              >
                Inspect Trace
              </button>
            </div>
            <div className="p-2 space-y-1.5 max-h-[210px] overflow-y-auto">
              {agents.map((ag) => (
                <div
                  key={ag.agent_id}
                  className="bg-[#0F131C] border border-[#232A3B] rounded px-2.5 py-1.5 flex items-start justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-medium text-[#E2E8F0] truncate">
                      {ag.agent_name}
                    </div>
                    <div className="text-[11px] text-[#94A3B8] line-clamp-1">{ag.explanation}</div>
                  </div>
                  <div className="flex flex-col items-end shrink-0 gap-1">
                    <StatusBadge value={ag.status} />
                    <span className="text-[10px] font-mono text-[#64748B] tabular-nums">
                      {ag.duration_ms.toFixed(1)} ms
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Critical Alerts */}
          <section
            aria-label="Critical Operational Alerts"
            className="bg-[#111622] border border-[#232A3B] rounded flex flex-col"
          >
            <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-3.5 h-3.5 text-[#DC2626]" aria-hidden="true" />
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                  Critical Alerts
                </h2>
              </div>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#DC2626]/15 text-[#F87171] border border-[#DC2626]/40">
                {alerts.length} Active
              </span>
            </div>
            <div className="p-2 space-y-1.5 max-h-[155px] overflow-y-auto">
              {alerts.map((al) => (
                <div
                  key={al.id}
                  className="bg-[#0F131C] border border-[#232A3B] rounded px-2.5 py-1.5 space-y-0.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[#E2E8F0] truncate">{al.title}</span>
                    <StatusBadge value={al.severity} />
                  </div>
                  <p className="text-[11px] text-[#94A3B8] line-clamp-2">{al.detail}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Real-Time WebSocket Stream */}
          <section
            aria-label="Real-Time WebSocket Event Log"
            className="bg-[#111622] border border-[#232A3B] rounded flex flex-col"
          >
            <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Radio className="w-3.5 h-3.5 text-[#EA580C]" aria-hidden="true" />
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                  Live WebSocket Events
                </h2>
              </div>
              <span className="text-[10px] font-mono text-[#64748B]">
                {recentEvents.length} received
              </span>
            </div>
            <div className="p-2 space-y-1 max-h-[115px] overflow-y-auto font-mono text-[10px]">
              {recentEvents.length === 0 ? (
                <div className="text-[#64748B] px-1 py-2">
                  Subscribed to /api/ws. Actions and orchestrator runs stream here live.
                </div>
              ) : (
                recentEvents.slice(0, 8).map((ev) => (
                  <div
                    key={ev.event_id}
                    className="flex items-center justify-between gap-2 bg-[#0F131C] border border-[#232A3B] rounded px-2 py-1"
                  >
                    <span className="text-[#EA580C] truncate">{ev.event_type}</span>
                    <span className="text-[#64748B] shrink-0">#{ev.sequence}</span>
                  </div>
                ))
              )}
            </div>
          </section>
        </div>
      </div>

      {/* Bottom Split: Delivery Queue & Optimisation Comparison */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <section
          aria-label="Delivery Proposal Queue"
          className="bg-[#111622] border border-[#232A3B] rounded flex flex-col overflow-hidden"
        >
          <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Active Delivery Queue
            </h2>
            <button
              type="button"
              onClick={() => onSelectScreen("deliveries")}
              className="text-[11px] font-mono text-[#EA580C] hover:underline"
            >
              Open Delivery Planner
            </button>
          </div>
          <div role="region" aria-label="Delivery queue table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">
                    ID
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Route
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Payload
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Status
                  </th>
                  <th scope="col" className="px-3 py-2 text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] tabular-nums">
                {deliveries.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-3 py-4 text-center text-[#94A3B8]">
                      No feasible delivery proposals generated under current constraints.
                    </td>
                  </tr>
                ) : (
                  deliveries.map((d) => {
                    const next = NEXT_STATUS[d.status];
                    return (
                      <tr key={d.id} className="hover:bg-[#161C2A]/50">
                        <td className="px-3 py-2 font-mono font-semibold text-[#EA580C]">{d.id}</td>
                        <td className="px-3 py-2">
                          <div className="text-[#E2E8F0] font-medium">
                            {d.source_warehouse_id} &rarr; {d.destination_community_name}
                          </div>
                          <div className="text-[10px] font-mono text-[#64748B]">
                            {d.vehicle_id} | {d.distance_km} km | {d.eta_minutes} min
                          </div>
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-[#94A3B8]">
                          {d.supplies.water_liters.toLocaleString()}L / {d.supplies.food_packs}F /{" "}
                          {d.supplies.medical_kits}M
                        </td>
                        <td className="px-3 py-2">
                          <StatusBadge value={d.status} />
                        </td>
                        <td className="px-3 py-2 text-right">
                          {d.status === "PENDING_APPROVAL" ? (
                            <div className="inline-flex gap-1">
                              <button
                                type="button"
                                disabled={busyAction !== null}
                                onClick={() => onApproveDelivery(d.id)}
                                className="px-2 py-1 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white text-[11px] font-semibold transition-colors"
                              >
                                Approve
                              </button>
                              <button
                                type="button"
                                disabled={busyAction !== null}
                                onClick={() => onRejectDelivery(d.id)}
                                className="px-2 py-1 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] disabled:opacity-50 text-[#94A3B8] text-[11px]"
                              >
                                Reject
                              </button>
                            </div>
                          ) : next ? (
                            <button
                              type="button"
                              disabled={busyAction !== null}
                              onClick={() => onAdvanceDeliveryStatus(d.id, next)}
                              className="px-2 py-1 rounded bg-[#161C2A] hover:bg-[#1E2638] disabled:opacity-50 text-[#E2E8F0] border border-[#232A3B] text-[11px] font-medium transition-colors"
                            >
                              Mark {next.replace(/_/g, " ")}
                            </button>
                          ) : (
                            <span className="text-[11px] font-mono text-[#94A3B8]">{d.status}</span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section
          aria-label="Optimisation vs Baseline Comparison"
          className="bg-[#111622] border border-[#232A3B] rounded flex flex-col overflow-hidden"
        >
          <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Deterministic Optimisation vs Baseline
            </h2>
            <span className="text-[10px] font-mono text-[#38BDF8]">
              Calculated Live From Actual Results
            </span>
          </div>
          <div role="region" aria-label="Optimisation comparison table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">
                    Calculated Metric
                  </th>
                  <th scope="col" className="px-3 py-2 text-right">
                    Nearest-WH Baseline
                  </th>
                  <th scope="col" className="px-3 py-2 text-right">
                    Priority Optimiser
                  </th>
                  <th scope="col" className="px-3 py-2 text-right">
                    Delta
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] font-mono tabular-nums">
                <tr>
                  <td className="px-3 py-2 font-sans text-[#E2E8F0]">Critical Priority Coverage</td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.baseline.critical_priority_coverage_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#EA580C] font-semibold">
                    {optimisation.optimised.critical_priority_coverage_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#4ADE80]">
                    {optimisation.critical_coverage_delta_pct >= 0 ? "+" : ""}
                    {optimisation.critical_coverage_delta_pct}%
                  </td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-sans text-[#E2E8F0]">Medical Kit Fulfilment</td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.baseline.medical_fulfilled_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#EA580C] font-semibold">
                    {optimisation.optimised.medical_fulfilled_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#4ADE80]">
                    {(
                      optimisation.optimised.medical_fulfilled_pct -
                      optimisation.baseline.medical_fulfilled_pct
                    ).toFixed(1)}
                    %
                  </td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-sans text-[#E2E8F0]">Overall Demand Fulfilled</td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.baseline.fulfilled_demand_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#E2E8F0]">
                    {optimisation.optimised.fulfilled_demand_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#38BDF8]">
                    {optimisation.fulfilled_demand_delta_pct >= 0 ? "+" : ""}
                    {optimisation.fulfilled_demand_delta_pct}%
                  </td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-sans text-[#E2E8F0]">Fleet Capacity Utilisation</td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.baseline.resource_utilisation_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#E2E8F0]">
                    {optimisation.optimised.resource_utilisation_pct}%
                  </td>
                  <td className="px-3 py-2 text-right text-[#38BDF8]">
                    {optimisation.utilisation_delta_pct >= 0 ? "+" : ""}
                    {optimisation.utilisation_delta_pct}%
                  </td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-sans text-[#E2E8F0]">Total Route Distance</td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.baseline.total_distance_km} km
                  </td>
                  <td className="px-3 py-2 text-right text-[#E2E8F0]">
                    {optimisation.optimised.total_distance_km} km
                  </td>
                  <td className="px-3 py-2 text-right text-[#94A3B8]">
                    {optimisation.distance_delta_km >= 0 ? "+" : ""}
                    {optimisation.distance_delta_km} km
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="px-3 py-2 bg-[#0F131C] border-t border-[#232A3B] text-[11px] text-[#94A3B8] space-y-1">
            {optimisation.tradeoffs.map((t, idx) => (
              <div key={idx}>{t}</div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
