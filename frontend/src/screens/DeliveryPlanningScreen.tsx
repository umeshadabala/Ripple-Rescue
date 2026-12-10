import { useEffect, useState } from "react";
import { CheckCircle2, FastForward, MapPin, ShieldAlert, Truck, XCircle } from "lucide-react";
import type { DashboardResponse, DeliveryStatus } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";
import { TacticalMap } from "../components/TacticalMap";

interface DeliveryPlanningScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onApproveDelivery: (id: string) => void;
  onRejectDelivery: (id: string, reason?: string) => void;
  onAdvanceDeliveryStatus: (id: string, nextStatus: DeliveryStatus) => void;
  onToggleRoadClosure: (hazardId: string) => void;
  onAddRoadClosure: (
    name: string,
    lat: number,
    lon: number,
    radiusKm: number,
    reason: string
  ) => void;
  onRecalculate: () => void;
}

const NEXT_STATUS: Partial<Record<DeliveryStatus, DeliveryStatus>> = {
  APPROVED: "DISPATCHED",
  DISPATCHED: "IN_TRANSIT",
  IN_TRANSIT: "DELIVERED",
};

export function DeliveryPlanningScreen({
  data,
  busyAction,
  onApproveDelivery,
  onRejectDelivery,
  onAdvanceDeliveryStatus,
  onToggleRoadClosure,
  onAddRoadClosure,
  onRecalculate,
}: DeliveryPlanningScreenProps) {
  const [selectedId, setSelectedId] = useState<string>(data.deliveries[0]?.id ?? "");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [closureName, setClosureName] = useState("Arterial Corridor Flood Closure");
  const [closureLat, setClosureLat] = useState(
    data.emergency_incidents[0]?.coordinates.lat.toFixed(4) ?? "16.5160"
  );
  const [closureLon, setClosureLon] = useState(
    data.emergency_incidents[0]?.coordinates.lon.toFixed(4) ?? "80.6420"
  );
  const [closureRadius, setClosureRadius] = useState("1.0");
  const [rejectReason, setRejectReason] = useState("");

  useEffect(() => {
    if (!data.deliveries.some((d) => d.id === selectedId)) {
      setSelectedId(data.deliveries[0]?.id ?? "");
    }
  }, [data.deliveries, selectedId]);

  const filteredDeliveries = data.deliveries.filter(
    (d) => statusFilter === "ALL" || d.status === statusFilter
  );

  const selectedProposal =
    data.deliveries.find((d) => d.id === selectedId) ?? filteredDeliveries[0] ?? null;
  const selectedNext = selectedProposal ? NEXT_STATUS[selectedProposal.status] : undefined;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <section
          aria-label="Simulated Road Closures and Route Controls"
          className="xl:col-span-5 bg-[#111622] border border-[#232A3B] rounded flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#DC2626]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Simulated Road Closures &amp; Corridors
              </h2>
            </div>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={onRecalculate}
              className="px-2 py-1 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white text-[11px] font-semibold"
            >
              Recalculate Allocation
            </button>
          </div>
          <div className="p-3 space-y-2.5 text-xs flex-1">
            {data.hazards.map((hz) => (
              <div
                key={hz.id}
                className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 flex items-start justify-between gap-3"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-[#E2E8F0]">{hz.id}</span>
                    <span className="font-medium text-[#E2E8F0]">{hz.name}</span>
                  </div>
                  <div className="text-[11px] font-mono text-[#64748B] mt-0.5">
                    {hz.coordinates.lat.toFixed(4)}, {hz.coordinates.lon.toFixed(4)} &bull;{" "}
                    {hz.radius_km} km
                  </div>
                  <p className="text-[11px] text-[#94A3B8] mt-1">{hz.description}</p>
                </div>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() => onToggleRoadClosure(hz.id)}
                  className={`shrink-0 px-2.5 py-1 rounded text-[11px] font-mono font-semibold border transition-colors ${
                    hz.active
                      ? "bg-[#DC2626]/20 text-[#F87171] border-[#DC2626]/50 hover:bg-[#DC2626]/30"
                      : "bg-[#161C2A] text-[#94A3B8] border-[#232A3B] hover:text-[#E2E8F0]"
                  }`}
                >
                  {hz.active ? "ACTIVE (Clear)" : "INACTIVE (Block)"}
                </button>
              </div>
            ))}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                const lat = parseFloat(closureLat);
                const lon = parseFloat(closureLon);
                const rad = parseFloat(closureRadius);
                if (!Number.isNaN(lat) && !Number.isNaN(lon) && !Number.isNaN(rad)) {
                  onAddRoadClosure(
                    closureName,
                    lat,
                    lon,
                    rad,
                    "Operator-simulated corridor closure"
                  );
                }
              }}
              className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 space-y-2"
            >
              <div className="text-[11px] font-mono uppercase text-[#94A3B8]">
                Simulate New Road Closure
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                <div className="col-span-2 sm:col-span-4">
                  <label htmlFor="closure-name" className="sr-only">
                    Closure Name
                  </label>
                  <input
                    id="closure-name"
                    type="text"
                    required
                    value={closureName}
                    onChange={(e) => setClosureName(e.target.value)}
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] text-xs text-[#E2E8F0]"
                  />
                </div>
                <div>
                  <label
                    htmlFor="closure-lat"
                    className="block text-[10px] font-mono text-[#64748B]"
                  >
                    Lat
                  </label>
                  <input
                    id="closure-lat"
                    type="number"
                    step="0.0001"
                    required
                    value={closureLat}
                    onChange={(e) => setClosureLat(e.target.value)}
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono text-xs"
                  />
                </div>
                <div>
                  <label
                    htmlFor="closure-lon"
                    className="block text-[10px] font-mono text-[#64748B]"
                  >
                    Lon
                  </label>
                  <input
                    id="closure-lon"
                    type="number"
                    step="0.0001"
                    required
                    value={closureLon}
                    onChange={(e) => setClosureLon(e.target.value)}
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono text-xs"
                  />
                </div>
                <div>
                  <label
                    htmlFor="closure-rad"
                    className="block text-[10px] font-mono text-[#64748B]"
                  >
                    Radius (km)
                  </label>
                  <input
                    id="closure-rad"
                    type="number"
                    step="0.1"
                    min="0.2"
                    max="25"
                    required
                    value={closureRadius}
                    onChange={(e) => setClosureRadius(e.target.value)}
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono text-xs"
                  />
                </div>
                <div className="flex items-end">
                  <button
                    type="submit"
                    disabled={busyAction !== null}
                    className="w-full py-1 px-2 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] text-xs font-medium text-[#E2E8F0]"
                  >
                    Add Closure
                  </button>
                </div>
              </div>
            </form>
          </div>
        </section>

        <div className="xl:col-span-7">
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
            disasterFeed={data.disaster_feed}
            selectedDeliveryId={selectedProposal?.id ?? null}
          />
        </div>
      </div>

      {/* Bottom Primary Section: Proposals Table + Proposal Detail Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <section
          aria-label="Structured Delivery Proposals"
          className="xl:col-span-7 bg-[#111622] border border-[#232A3B] rounded overflow-hidden flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Truck className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Structured Delivery Proposals ({filteredDeliveries.length})
              </h2>
            </div>
            <label className="text-[11px] font-mono flex items-center gap-1.5">
              <span className="text-[#94A3B8]">Filter:</span>
              <select
                aria-label="Filter deliveries by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-2 py-0.5 rounded bg-[#0B0E14] border border-[#232A3B] text-[11px]"
              >
                <option value="ALL">All Statuses</option>
                <option value="PENDING_APPROVAL">Pending Approval</option>
                <option value="APPROVED">Approved</option>
                <option value="DISPATCHED">Dispatched</option>
                <option value="IN_TRANSIT">In Transit</option>
                <option value="DELIVERED">Delivered</option>
                <option value="REJECTED">Rejected</option>
                <option value="FAILED">Failed</option>
              </select>
            </label>
          </div>
          <div role="region" aria-label="Delivery proposals table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">
                    Proposal
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Source Warehouse
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Destination
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Vehicle
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Supplies (W / F / M)
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] tabular-nums">
                {filteredDeliveries.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-6 text-center text-[#94A3B8]">
                      No delivery proposals match the current filter.
                    </td>
                  </tr>
                ) : (
                  filteredDeliveries.map((prop) => {
                    const isSel = prop.id === selectedProposal?.id;
                    return (
                      <tr
                        key={prop.id}
                        onClick={() => setSelectedId(prop.id)}
                        className={`cursor-pointer transition-colors ${
                          isSel
                            ? "bg-[#161C2A] border-l-2 border-l-[#EA580C]"
                            : "hover:bg-[#161C2A]/50"
                        }`}
                      >
                        <td className="px-3 py-2.5 font-mono font-semibold text-[#EA580C]">
                          {prop.id}
                        </td>
                        <td className="px-3 py-2.5">{prop.source_warehouse_name}</td>
                        <td className="px-3 py-2.5 font-medium text-[#E2E8F0]">
                          {prop.destination_community_name}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-[#94A3B8]">
                          {prop.vehicle_id}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px]">
                          {prop.supplies.water_liters.toLocaleString()}L /{" "}
                          {prop.supplies.food_packs.toLocaleString()} / {prop.supplies.medical_kits}
                        </td>
                        <td className="px-3 py-2.5">
                          <StatusBadge value={prop.status} />
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Proposal Detail Inspector */}
        <section
          aria-label="Proposal Detail Inspector"
          className="xl:col-span-5 bg-[#111622] border border-[#232A3B] rounded flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <MapPin className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Proposal Detail &amp; Milestones
              </h2>
            </div>
            {selectedProposal && (
              <span className="text-[11px] font-mono text-[#EA580C]">{selectedProposal.id}</span>
            )}
          </div>

          {selectedProposal ? (
            <div className="p-4 space-y-3 text-xs flex-1 flex flex-col">
              <div className="bg-[#0F131C] border border-[#232A3B] rounded p-3 flex items-center justify-between">
                <div>
                  <div className="text-[10px] font-mono text-[#94A3B8] uppercase">
                    Human Authorisation Gate
                  </div>
                  <div className="text-sm font-semibold text-[#E2E8F0] mt-0.5">
                    {selectedProposal.source_warehouse_id} &rarr;{" "}
                    {selectedProposal.destination_community_name}
                  </div>
                </div>
                <StatusBadge value={selectedProposal.status} />
              </div>

              <div className="grid grid-cols-2 gap-2 font-mono tabular-nums">
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">WATER</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.supplies.water_liters.toLocaleString()} L
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">FOOD RATIONS</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.supplies.food_packs.toLocaleString()} packs
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">MEDICAL KITS</div>
                  <div className="text-sm font-bold text-[#EA580C]">
                    {selectedProposal.supplies.medical_kits} kits
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">PAYLOAD WEIGHT</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.payload_weight_kg.toLocaleString()} kg
                  </div>
                </div>
              </div>

              <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 space-y-1 font-mono text-[11px] tabular-nums">
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Distance / Est. ETA:</span>
                  <span>
                    {selectedProposal.distance_km} km / {selectedProposal.eta_minutes} min
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Route Source / Wx Risk:</span>
                  <span className="text-[#38BDF8]">
                    {selectedProposal.route_source} / {selectedProposal.weather_risk}
                  </span>
                </div>
              </div>

              <p className="text-[11px] text-[#94A3B8] bg-[#0F131C] border border-[#232A3B] rounded p-2">
                {selectedProposal.rationale}
              </p>

              {/* Delivery Milestones Trail */}
              <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 space-y-1.5">
                <div className="text-[10px] font-mono uppercase text-[#94A3B8]">
                  Delivery Milestones ({selectedProposal.milestones.length})
                </div>
                <ul className="space-y-1 text-[11px]">
                  {selectedProposal.milestones.map((m, idx) => (
                    <li key={idx} className="flex items-start justify-between gap-2">
                      <span className="font-mono text-[#E2E8F0]">
                        {m.status}: <span className="font-sans text-[#94A3B8]">{m.note}</span>
                      </span>
                      <span className="font-mono text-[10px] text-[#64748B] shrink-0">
                        {m.timestamp.slice(11, 19)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {selectedProposal.status === "PENDING_APPROVAL" && (
                <div className="space-y-2 mt-auto pt-2 border-t border-[#232A3B]">
                  <input
                    type="text"
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Optional approval note or rejection reason"
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] text-xs"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={busyAction !== null}
                      onClick={() => onApproveDelivery(selectedProposal.id)}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold"
                    >
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                      <span>Approve &amp; Reserve Stock</span>
                    </button>
                    <button
                      type="button"
                      disabled={busyAction !== null}
                      onClick={() =>
                        onRejectDelivery(selectedProposal.id, rejectReason || undefined)
                      }
                      className="inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded bg-[#DC2626]/15 hover:bg-[#DC2626]/25 border border-[#DC2626]/40 disabled:opacity-50 text-[#F87171] font-semibold"
                    >
                      <XCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Reject</span>
                    </button>
                  </div>
                </div>
              )}

              {selectedNext && (
                <div className="flex gap-2 mt-auto pt-2 border-t border-[#232A3B]">
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => onAdvanceDeliveryStatus(selectedProposal.id, selectedNext)}
                    className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] disabled:opacity-50 text-[#E2E8F0] font-semibold"
                  >
                    <FastForward className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
                    <span>Advance to {selectedNext.replace(/_/g, " ")}</span>
                  </button>
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => onAdvanceDeliveryStatus(selectedProposal.id, "FAILED")}
                    className="px-3 py-2 rounded bg-[#DC2626]/15 border border-[#DC2626]/40 text-[#F87171] font-semibold"
                  >
                    Mark Failed
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="p-6 text-xs text-[#94A3B8]">
              Select a delivery proposal to inspect cargo, milestones, and approval controls.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
