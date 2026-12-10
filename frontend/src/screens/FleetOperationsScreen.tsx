import { Truck, Wrench } from "lucide-react";
import type { DashboardResponse } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

interface FleetOperationsScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onToggleBreakdown: (vehicleId: string) => void;
}

export function FleetOperationsScreen({
  data,
  busyAction,
  onToggleBreakdown,
}: FleetOperationsScreenProps) {
  const { vehicles, deliveries } = data;
  const available = vehicles.filter((v) => v.status === "AVAILABLE");
  const assigned = vehicles.filter((v) => v.status === "ASSIGNED" || v.status === "EN_ROUTE");
  const unavailable = vehicles.filter((v) => v.status === "UNAVAILABLE");
  const totalAvailKg = available.reduce((s, v) => s + v.capacity_kg, 0);

  return (
    <div className="space-y-4">
      {/* Fleet Summary Strip */}
      <section aria-label="Fleet Readiness Metrics" className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="text-[11px] font-mono uppercase text-[#94A3B8]">Total Fleet Units</div>
          <div className="mt-1.5 text-2xl font-mono font-bold tabular-nums">{vehicles.length}</div>
        </div>
        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="text-[11px] font-mono uppercase text-[#94A3B8]">Available</div>
          <div className="mt-1.5 text-2xl font-mono font-bold text-[#4ADE80] tabular-nums">
            {available.length}
          </div>
          <div className="text-[11px] font-mono text-[#94A3B8]">
            {totalAvailKg.toLocaleString()} kg capacity
          </div>
        </div>
        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="text-[11px] font-mono uppercase text-[#94A3B8]">Assigned / En-Route</div>
          <div className="mt-1.5 text-2xl font-mono font-bold text-[#38BDF8] tabular-nums">
            {assigned.length}
          </div>
        </div>
        <div className="bg-[#111622] border border-[#232A3B] rounded p-3">
          <div className="text-[11px] font-mono uppercase text-[#94A3B8]">Unavailable / Breakdown</div>
          <div className="mt-1.5 text-2xl font-mono font-bold text-[#F87171] tabular-nums">
            {unavailable.length}
          </div>
        </div>
      </section>

      {/* Fleet Registry Table */}
      <section
        aria-label="Fleet Operations Registry"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Truck className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Response Vehicle Fleet &amp; Breakdown Simulation
            </h2>
          </div>
          <span className="text-[11px] font-mono text-[#94A3B8]">
            Overlapping Assignments Blocked
          </span>
        </div>

        <div tabIndex={0} role="region" aria-label="Fleet vehicle table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">Vehicle ID &amp; Callsign</th>
                <th scope="col" className="px-3 py-2">Home Depot</th>
                <th scope="col" className="px-3 py-2">Coordinates</th>
                <th scope="col" className="px-3 py-2 text-right">Capacity</th>
                <th scope="col" className="px-3 py-2">Status</th>
                <th scope="col" className="px-3 py-2">Assignment / Notes</th>
                <th scope="col" className="px-3 py-2 text-right">Simulation Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] tabular-nums">
              {vehicles.map((veh) => {
                const stagedProposal = deliveries.find((d) => d.vehicle_id === veh.id);
                const isUnavailable = veh.status === "UNAVAILABLE";
                const lockedInTransit =
                  veh.status === "EN_ROUTE" ||
                  stagedProposal?.status === "DISPATCHED" ||
                  stagedProposal?.status === "IN_TRANSIT";

                return (
                  <tr key={veh.id} className="hover:bg-[#161C2A]/50">
                    <td className="px-3 py-2.5">
                      <div className="font-semibold text-[#E2E8F0]">{veh.callsign}</div>
                      <div className="text-[10px] font-mono text-[#64748B]">
                        {veh.id} &bull; {veh.vehicle_type}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[#94A3B8]">
                      {veh.home_warehouse_id}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-[#94A3B8]">
                      {veh.coordinates.lat.toFixed(4)}, {veh.coordinates.lon.toFixed(4)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-semibold">
                      {veh.capacity_kg.toLocaleString()} kg
                    </td>
                    <td className="px-3 py-2.5">
                      <StatusBadge value={veh.status} />
                    </td>
                    <td className="px-3 py-2.5 text-[11px] text-[#94A3B8]">
                      {veh.breakdown_reason ? (
                        <span className="text-[#F87171]">{veh.breakdown_reason}</span>
                      ) : veh.assigned_delivery_id ? (
                        <span className="font-mono text-[#38BDF8]">
                          Locked to {veh.assigned_delivery_id}
                        </span>
                      ) : stagedProposal ? (
                        <span className="font-mono text-[#94A3B8]">
                          Proposed: {stagedProposal.id} ({stagedProposal.destination_community_id})
                        </span>
                      ) : (
                        <span>Standby at depot</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <button
                        type="button"
                        disabled={busyAction !== null || lockedInTransit}
                        onClick={() => onToggleBreakdown(veh.id)}
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium border transition-colors disabled:opacity-50 ${
                          isUnavailable
                            ? "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40 hover:bg-[#16A34A]/25"
                            : "bg-[#DC2626]/15 text-[#F87171] border-[#DC2626]/40 hover:bg-[#DC2626]/25"
                        }`}
                      >
                        <Wrench className="w-3 h-3" aria-hidden="true" />
                        <span>
                          {isUnavailable ? "Restore Vehicle" : "Simulate Breakdown"}
                        </span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
