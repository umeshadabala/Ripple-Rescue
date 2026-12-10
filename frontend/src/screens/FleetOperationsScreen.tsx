import { useState } from "react";
import { PlusCircle, Truck, Wrench } from "lucide-react";
import type { DashboardResponse } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

interface FleetOperationsScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onToggleBreakdown: (vehicleId: string) => void;
  onCreateVehicle: (payload: {
    callsign: string;
    vehicle_type: string;
    driver_name: string;
    home_warehouse_id: string;
    capacity_kg: number;
  }) => void;
}

export function FleetOperationsScreen({
  data,
  busyAction,
  onToggleBreakdown,
  onCreateVehicle,
}: FleetOperationsScreenProps) {
  const { vehicles, deliveries, warehouses } = data;
  const available = vehicles.filter((v) => v.status === "AVAILABLE");
  const assigned = vehicles.filter((v) => v.status === "ASSIGNED" || v.status === "EN_ROUTE");
  const unavailable = vehicles.filter((v) => v.status === "UNAVAILABLE");
  const totalAvailKg = available.reduce((s, v) => s + v.capacity_kg, 0);

  const [callsign, setCallsign] = useState("");
  const [vehType, setVehType] = useState("Heavy Cargo Truck");
  const [driverName, setDriverName] = useState("Assigned Operator");
  const [homeWh, setHomeWh] = useState(warehouses[0]?.id ?? "");
  const [capacityKg, setCapacityKg] = useState("7000");

  return (
    <div className="space-y-4">
      {/* Fleet Summary Strip */}
      <section
        aria-label="Fleet Readiness Metrics"
        className="grid grid-cols-2 lg:grid-cols-4 gap-3"
      >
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
          <div className="text-[11px] font-mono uppercase text-[#94A3B8]">
            Unavailable / Breakdown
          </div>
          <div className="mt-1.5 text-2xl font-mono font-bold text-[#F87171] tabular-nums">
            {unavailable.length}
          </div>
        </div>
      </section>

      {/* Register Vehicle Form */}
      <section
        aria-label="Register Response Vehicle"
        className="bg-[#111622] border border-[#232A3B] rounded p-3.5 space-y-2.5"
      >
        <div className="flex items-center gap-2 border-b border-[#232A3B] pb-2">
          <PlusCircle className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
            Register New Response Vehicle
          </h2>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const cap = parseFloat(capacityKg);
            if (callsign.trim() && homeWh && !Number.isNaN(cap) && cap >= 50) {
              onCreateVehicle({
                callsign: callsign.trim(),
                vehicle_type: vehType.trim(),
                driver_name: driverName.trim(),
                home_warehouse_id: homeWh,
                capacity_kg: cap,
              });
              setCallsign("");
            }
          }}
          className="grid grid-cols-1 sm:grid-cols-5 gap-2 text-xs"
        >
          <div>
            <label htmlFor="veh-callsign" className="block text-[10px] font-mono text-[#94A3B8]">
              Callsign / Plate
            </label>
            <input
              id="veh-callsign"
              type="text"
              required
              value={callsign}
              onChange={(e) => setCallsign(e.target.value)}
              placeholder="e.g., TN-09-RR-501"
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
            />
          </div>
          <div>
            <label htmlFor="veh-type" className="block text-[10px] font-mono text-[#94A3B8]">
              Vehicle Type
            </label>
            <input
              id="veh-type"
              type="text"
              required
              value={vehType}
              onChange={(e) => setVehType(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
            />
          </div>
          <div>
            <label htmlFor="veh-driver" className="block text-[10px] font-mono text-[#94A3B8]">
              Driver / Crew Lead
            </label>
            <input
              id="veh-driver"
              type="text"
              required
              value={driverName}
              onChange={(e) => setDriverName(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
            />
          </div>
          <div>
            <label htmlFor="veh-wh" className="block text-[10px] font-mono text-[#94A3B8]">
              Home Warehouse
            </label>
            <select
              id="veh-wh"
              value={homeWh}
              onChange={(e) => setHomeWh(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
            >
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.id}: {w.name}
                </option>
              ))}
            </select>
          </div>
          <div className="flex gap-1.5 items-end">
            <div className="flex-1">
              <label htmlFor="veh-cap" className="block text-[10px] font-mono text-[#94A3B8]">
                Capacity (kg)
              </label>
              <input
                id="veh-cap"
                type="number"
                min="50"
                required
                value={capacityKg}
                onChange={(e) => setCapacityKg(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
            <button
              type="submit"
              disabled={busyAction !== null}
              className="px-3 py-1.5 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold"
            >
              Add
            </button>
          </div>
        </form>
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

        <div role="region" aria-label="Fleet vehicle table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">
                  Vehicle &amp; Driver
                </th>
                <th scope="col" className="px-3 py-2">
                  Depot
                </th>
                <th scope="col" className="px-3 py-2">
                  Tracking Mode
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Capacity
                </th>
                <th scope="col" className="px-3 py-2">
                  Status
                </th>
                <th scope="col" className="px-3 py-2">
                  Assignment / Notes
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Simulation Action
                </th>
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
                        {veh.id} &bull; {veh.vehicle_type} &bull; Driver: {veh.driver_name}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[#94A3B8]">
                      {veh.home_warehouse_id}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[10px] text-[#94A3B8]">
                      {veh.tracking_mode}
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
                        <span>{isUnavailable ? "Restore Vehicle" : "Simulate Breakdown"}</span>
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
