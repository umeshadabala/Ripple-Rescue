import { Warehouse as WarehouseIcon } from "lucide-react";
import type { DashboardResponse } from "../types/api";

interface ResourceInventoryScreenProps {
  data: DashboardResponse;
}

export function ResourceInventoryScreen({ data }: ResourceInventoryScreenProps) {
  const { warehouses, demand_assessments } = data;

  const totalAvail = {
    water: warehouses.reduce((s, w) => s + w.available_stock.water_liters, 0),
    food: warehouses.reduce((s, w) => s + w.available_stock.food_packs, 0),
    med: warehouses.reduce((s, w) => s + w.available_stock.medical_kits, 0),
  };
  const totalReserved = {
    water: warehouses.reduce((s, w) => s + w.reserved_stock.water_liters, 0),
    food: warehouses.reduce((s, w) => s + w.reserved_stock.food_packs, 0),
    med: warehouses.reduce((s, w) => s + w.reserved_stock.medical_kits, 0),
  };
  const totalDispatched = {
    water: warehouses.reduce((s, w) => s + w.dispatched_stock.water_liters, 0),
    food: warehouses.reduce((s, w) => s + w.dispatched_stock.food_packs, 0),
    med: warehouses.reduce((s, w) => s + w.dispatched_stock.medical_kits, 0),
  };
  const totalDemand = {
    water: demand_assessments.reduce((s, a) => s + a.net_deficit.water_liters, 0),
    food: demand_assessments.reduce((s, a) => s + a.net_deficit.food_packs, 0),
    med: demand_assessments.reduce((s, a) => s + a.net_deficit.medical_kits, 0),
  };

  return (
    <div className="space-y-4">
      {/* Aggregate Category Ledger */}
      <section aria-label="Aggregate Supply Balance" className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          {
            label: "Potable Water (Liters)",
            avail: totalAvail.water,
            reserved: totalReserved.water,
            dispatched: totalDispatched.water,
            demand: totalDemand.water,
          },
          {
            label: "Food Ration Packs",
            avail: totalAvail.food,
            reserved: totalReserved.food,
            dispatched: totalDispatched.food,
            demand: totalDemand.food,
          },
          {
            label: "Emergency Medical Kits",
            avail: totalAvail.med,
            reserved: totalReserved.med,
            dispatched: totalDispatched.med,
            demand: totalDemand.med,
          },
        ].map((cat) => {
          const shortage = Math.max(0, cat.demand - cat.avail);
          const coveragePct =
            cat.demand > 0 ? Math.min(100, Math.round((cat.avail / cat.demand) * 100)) : 100;
          return (
            <div key={cat.label} className="bg-[#111622] border border-[#232A3B] rounded p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-mono font-semibold uppercase text-[#E2E8F0]">
                  {cat.label}
                </h2>
                <span className="text-[11px] font-mono text-[#EA580C] tabular-nums">
                  {coveragePct}% vs Net Demand
                </span>
              </div>
              <div className="w-full h-2 bg-[#0B0E14] rounded overflow-hidden border border-[#232A3B]">
                <div
                  className="h-full bg-[#EA580C]"
                  style={{ width: `${coveragePct}%` }}
                />
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs font-mono tabular-nums pt-1">
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">AVAILABLE</div>
                  <div className="text-sm font-bold text-[#4ADE80]">{cat.avail.toLocaleString()}</div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">RESERVED</div>
                  <div className="text-sm font-bold text-[#38BDF8]">{cat.reserved.toLocaleString()}</div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">DISPATCHED</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">{cat.dispatched.toLocaleString()}</div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">UNMET SHORTAGE</div>
                  <div className="text-sm font-bold text-[#F87171]">{shortage.toLocaleString()}</div>
                </div>
              </div>
            </div>
          );
        })}
      </section>

      {/* Per-Warehouse Breakdown Table */}
      <section
        aria-label="Warehouse Stock Ledger"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <WarehouseIcon className="w-4 h-4 text-[#0284C7]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Warehouse Inventory &amp; Reconciliation Ledger
            </h2>
          </div>
          <span className="text-[11px] font-mono text-[#94A3B8]">
            Zero-Negative-Stock Enforced
          </span>
        </div>
        <div tabIndex={0} role="region" aria-label="Warehouse inventory table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">Warehouse</th>
                <th scope="col" className="px-3 py-2">Coordinates</th>
                <th scope="col" className="px-3 py-2">Initial Stock (W / F / M)</th>
                <th scope="col" className="px-3 py-2">Available</th>
                <th scope="col" className="px-3 py-2">Reserved</th>
                <th scope="col" className="px-3 py-2">Dispatched</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] font-mono tabular-nums">
              {warehouses.map((wh) => (
                <tr key={wh.id} className="hover:bg-[#161C2A]/50">
                  <td className="px-3 py-2.5 font-sans">
                    <div className="font-semibold text-[#E2E8F0]">{wh.name}</div>
                    <div className="text-[10px] font-mono text-[#64748B]">{wh.id} (Simulated)</div>
                  </td>
                  <td className="px-3 py-2.5 text-[11px] text-[#94A3B8]">
                    {wh.coordinates.lat.toFixed(4)}, {wh.coordinates.lon.toFixed(4)}
                  </td>
                  <td className="px-3 py-2.5 text-[#94A3B8]">
                    {wh.initial_stock.water_liters.toLocaleString()}L /{" "}
                    {wh.initial_stock.food_packs.toLocaleString()} / {wh.initial_stock.medical_kits}
                  </td>
                  <td className="px-3 py-2.5 text-[#4ADE80] font-semibold">
                    {wh.available_stock.water_liters.toLocaleString()}L /{" "}
                    {wh.available_stock.food_packs.toLocaleString()} / {wh.available_stock.medical_kits}
                  </td>
                  <td className="px-3 py-2.5 text-[#38BDF8]">
                    {wh.reserved_stock.water_liters.toLocaleString()}L /{" "}
                    {wh.reserved_stock.food_packs.toLocaleString()} / {wh.reserved_stock.medical_kits}
                  </td>
                  <td className="px-3 py-2.5 text-[#E2E8F0]">
                    {wh.dispatched_stock.water_liters.toLocaleString()}L /{" "}
                    {wh.dispatched_stock.food_packs.toLocaleString()} / {wh.dispatched_stock.medical_kits}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
