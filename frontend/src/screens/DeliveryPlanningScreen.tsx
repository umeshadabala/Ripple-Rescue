import { useEffect, useState } from "react";
import { CheckCircle2, FastForward, MapPin, ShieldAlert, Truck } from "lucide-react";
import type { DashboardResponse, DeliveryStatus } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";
import { TacticalMap } from "../components/TacticalMap";

interface DeliveryPlanningScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onApproveDelivery: (id: string) => void;
  onAdvanceDeliveryStatus: (id: string, nextStatus: DeliveryStatus) => void;
  onToggleRoadClosure: (hazardId: string) => void;
  onAddRoadClosure: (name: string, lat: number, lon: number, radiusKm: number, reason: string) => void;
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
  onAdvanceDeliveryStatus,
  onToggleRoadClosure,
  onAddRoadClosure,
  onRecalculate,
}: DeliveryPlanningScreenProps) {
  const [selectedId, setSelectedId] = useState<string>(data.deliveries[0]?.id ?? "");
  const [closureName, setClosureName] = useState("Eluru Road Submersion");
  const [closureLat, setClosureLat] = useState("16.5160");
  const [closureLon, setClosureLon] = useState("80.6420");
  const [closureRadius, setClosureRadius] = useState("1.0");

  useEffect(() => {
    if (!data.deliveries.some((d) => d.id === selectedId)) {
      setSelectedId(data.deliveries[0]?.id ?? "");
    }
  }, [data.deliveries, selectedId]);

  const selectedProposal =
    data.deliveries.find((d) => d.id === selectedId) ?? data.deliveries[0] ?? null;
  const selectedNext = selectedProposal ? NEXT_STATUS[selectedProposal.status] : undefined;

  return (
    <div className="space-y-4">
      {/* Top Split: Road Closures + Community Deficits */}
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
                    {hz.radius_km} km radius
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
                  <label htmlFor="closure-name" className="sr-only">Closure Name</label>
                  <input
                    id="closure-name"
                    type="text"
                    required
                    value={closureName}
                    onChange={(e) => setClosureName(e.target.value)}
                    className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] text-xs text-[#E2E8F0]"
                    placeholder="Corridor name"
                  />
                </div>
                <div>
                  <label htmlFor="closure-lat" className="block text-[10px] font-mono text-[#64748B]">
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
                  <label htmlFor="closure-lon" className="block text-[10px] font-mono text-[#64748B]">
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
                  <label htmlFor="closure-rad" className="block text-[10px] font-mono text-[#64748B]">
                    Radius (km)
                  </label>
                  <input
                    id="closure-rad"
                    type="number"
                    step="0.1"
                    min="0.2"
                    max="20"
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

        {/* Map Highlighting Selected Delivery */}
        <div className="xl:col-span-7">
          <TacticalMap
            incidents={data.incidents}
            assessments={data.demand_assessments}
            warehouses={data.warehouses}
            vehicles={data.vehicles}
            hazards={data.hazards}
            routes={data.routes}
            deliveries={data.deliveries}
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
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Truck className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Structured Delivery Proposals
              </h2>
            </div>
            <span className="text-[11px] font-mono text-[#94A3B8]">
              {data.deliveries.length} Proposal(s)
            </span>
          </div>
          <div tabIndex={0} role="region" aria-label="Delivery proposals table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">Proposal ID</th>
                  <th scope="col" className="px-3 py-2">Source Warehouse</th>
                  <th scope="col" className="px-3 py-2">Destination</th>
                  <th scope="col" className="px-3 py-2">Vehicle</th>
                  <th scope="col" className="px-3 py-2">Supplies (W / F / M)</th>
                  <th scope="col" className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] tabular-nums">
                {data.deliveries.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-6 text-center text-[#94A3B8]">
                      No delivery proposals available under current constraints.
                    </td>
                  </tr>
                ) : (
                  data.deliveries.map((prop) => {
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
                          {prop.supplies.food_packs.toLocaleString()} /{" "}
                          {prop.supplies.medical_kits}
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
                Proposal Detail Inspector
              </h2>
            </div>
            {selectedProposal && (
              <span className="text-[11px] font-mono text-[#EA580C]">
                {selectedProposal.id}
              </span>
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
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5">
                  <div className="text-[10px] text-[#94A3B8]">WATER</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.supplies.water_liters.toLocaleString()} L
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5">
                  <div className="text-[10px] text-[#94A3B8]">FOOD RATIONS</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.supplies.food_packs.toLocaleString()} packs
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5">
                  <div className="text-[10px] text-[#94A3B8]">MEDICAL KITS</div>
                  <div className="text-sm font-bold text-[#EA580C]">
                    {selectedProposal.supplies.medical_kits} kits
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5">
                  <div className="text-[10px] text-[#94A3B8]">PAYLOAD WEIGHT</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {selectedProposal.payload_weight_kg.toLocaleString()} kg
                  </div>
                </div>
              </div>

              <div className="bg-[#0F131C] border border-[#232A3B] rounded p-3 space-y-1.5 font-mono text-[11px] tabular-nums">
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Assigned Vehicle:</span>
                  <span className="text-[#E2E8F0]">{selectedProposal.vehicle_callsign}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Road Distance / ETA:</span>
                  <span className="text-[#E2E8F0]">
                    {selectedProposal.distance_km} km / {selectedProposal.eta_minutes} min
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Route Source &amp; Confidence:</span>
                  <span className="text-[#38BDF8]">
                    {selectedProposal.route_source} (
                    {(selectedProposal.route_confidence * 100).toFixed(0)}%)
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#94A3B8]">Community Priority:</span>
                  <span className="text-[#EA580C]">
                    {selectedProposal.priority_score}/100 ({selectedProposal.priority_tier})
                  </span>
                </div>
              </div>

              <p className="text-[11px] text-[#94A3B8] bg-[#0F131C] border border-[#232A3B] rounded p-2.5">
                {selectedProposal.rationale}
              </p>

              <div className="flex gap-2 mt-auto pt-2 border-t border-[#232A3B]">
                {selectedProposal.status === "PENDING_APPROVAL" && (
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => onApproveDelivery(selectedProposal.id)}
                    className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold transition-colors"
                  >
                    <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                    <span>Approve Proposal &amp; Reserve Stock</span>
                  </button>
                )}
                {selectedNext && (
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onAdvanceDeliveryStatus(selectedProposal.id, selectedNext)
                    }
                    className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] disabled:opacity-50 text-[#E2E8F0] font-semibold transition-colors"
                  >
                    <FastForward className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
                    <span>Advance to {selectedNext.replace(/_/g, " ")}</span>
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className="p-6 text-xs text-[#94A3B8]">
              Select a delivery proposal to inspect cargo, route telemetry, and approval controls.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
