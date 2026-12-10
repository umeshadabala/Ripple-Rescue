import { useState } from "react";
import { PlusCircle, Save, Warehouse as WarehouseIcon } from "lucide-react";
import type { DashboardResponse, GeocodedLocation, SupplyBundle } from "../types/api";
import { LocationSearchInput } from "../components/LocationSearchInput";

interface ResourceInventoryScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onCreateWarehouse: (payload: {
    name: string;
    region: string;
    country: string;
    coordinates: { lat: number; lon: number };
    initial_stock: SupplyBundle;
  }) => void;
  onUpdateWarehouseStock: (warehouseId: string, stock: SupplyBundle) => void;
}

export function ResourceInventoryScreen({
  data,
  busyAction,
  onCreateWarehouse,
  onUpdateWarehouseStock,
}: ResourceInventoryScreenProps) {
  const { warehouses, demand_assessments } = data;
  const [whName, setWhName] = useState("");
  const [whRegion, setWhRegion] = useState("");
  const [whCountry, setWhCountry] = useState("");
  const [whLat, setWhLat] = useState("16.5200");
  const [whLon, setWhLon] = useState("80.7000");
  const [whWater, setWhWater] = useState("8000");
  const [whFood, setWhFood] = useState("2500");
  const [whMed, setWhMed] = useState("120");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editStock, setEditStock] = useState<SupplyBundle>({
    water_liters: 0,
    food_packs: 0,
    medical_kits: 0,
  });

  const handleGeocode = (loc: GeocodedLocation) => {
    setWhName((prev) => prev || `${loc.name} Relief Depot`);
    setWhRegion(loc.admin1 || loc.name);
    setWhCountry(loc.country || "Custom");
    setWhLat(loc.coordinates.lat.toFixed(4));
    setWhLon(loc.coordinates.lon.toFixed(4));
  };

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
      <section
        aria-label="Aggregate Supply Balance"
        className="grid grid-cols-1 md:grid-cols-3 gap-4"
      >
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
            <div
              key={cat.label}
              className="bg-[#111622] border border-[#232A3B] rounded p-4 space-y-2.5"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-mono font-semibold uppercase text-[#E2E8F0]">
                  {cat.label}
                </h2>
                <span className="text-[11px] font-mono text-[#EA580C] tabular-nums">
                  {coveragePct}% vs Net Demand
                </span>
              </div>
              <div className="w-full h-2 bg-[#0B0E14] rounded overflow-hidden border border-[#232A3B]">
                <div className="h-full bg-[#EA580C]" style={{ width: `${coveragePct}%` }} />
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs font-mono tabular-nums pt-1">
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">AVAILABLE</div>
                  <div className="text-sm font-bold text-[#4ADE80]">
                    {cat.avail.toLocaleString()}
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">RESERVED</div>
                  <div className="text-sm font-bold text-[#38BDF8]">
                    {cat.reserved.toLocaleString()}
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">DISPATCHED</div>
                  <div className="text-sm font-bold text-[#E2E8F0]">
                    {cat.dispatched.toLocaleString()}
                  </div>
                </div>
                <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2">
                  <div className="text-[10px] text-[#94A3B8]">UNMET SHORTAGE</div>
                  <div className="text-sm font-bold text-[#F87171]">
                    {shortage.toLocaleString()}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </section>

      {/* Add New Warehouse Form */}
      <section
        aria-label="Register Warehouse Depot"
        className="bg-[#111622] border border-[#232A3B] rounded p-3.5 space-y-3"
      >
        <div className="flex items-center gap-2 border-b border-[#232A3B] pb-2">
          <PlusCircle className="w-4 h-4 text-[#0284C7]" aria-hidden="true" />
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
            Add Relief Warehouse / Distribution Centre
          </h2>
        </div>

        <LocationSearchInput
          idPrefix="wh"
          label="Search Depot Location (Geocoding)"
          onSelect={handleGeocode}
        />

        <form
          onSubmit={(e) => {
            e.preventDefault();
            const lat = parseFloat(whLat);
            const lon = parseFloat(whLon);
            if (whName.trim() && !Number.isNaN(lat) && !Number.isNaN(lon)) {
              onCreateWarehouse({
                name: whName.trim(),
                region: whRegion.trim(),
                country: whCountry.trim(),
                coordinates: { lat, lon },
                initial_stock: {
                  water_liters: Math.max(0, parseInt(whWater, 10) || 0),
                  food_packs: Math.max(0, parseInt(whFood, 10) || 0),
                  medical_kits: Math.max(0, parseInt(whMed, 10) || 0),
                },
              });
              setWhName("");
            }
          }}
          className="grid grid-cols-2 sm:grid-cols-6 gap-2 text-xs"
        >
          <div className="col-span-2">
            <label htmlFor="wh-name" className="block text-[10px] font-mono text-[#94A3B8]">
              Warehouse Name
            </label>
            <input
              id="wh-name"
              type="text"
              required
              value={whName}
              onChange={(e) => setWhName(e.target.value)}
              placeholder="Central Relief Hub"
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
            />
          </div>
          <div>
            <label htmlFor="wh-lat" className="block text-[10px] font-mono text-[#94A3B8]">
              Lat
            </label>
            <input
              id="wh-lat"
              type="number"
              step="0.0001"
              required
              value={whLat}
              onChange={(e) => setWhLat(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
            />
          </div>
          <div>
            <label htmlFor="wh-lon" className="block text-[10px] font-mono text-[#94A3B8]">
              Lon
            </label>
            <input
              id="wh-lon"
              type="number"
              step="0.0001"
              required
              value={whLon}
              onChange={(e) => setWhLon(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
            />
          </div>
          <div>
            <label htmlFor="wh-water" className="block text-[10px] font-mono text-[#94A3B8]">
              Water (L)
            </label>
            <input
              id="wh-water"
              type="number"
              min="0"
              value={whWater}
              onChange={(e) => setWhWater(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
            />
          </div>
          <div className="grid grid-cols-2 gap-1">
            <div>
              <label htmlFor="wh-food" className="block text-[10px] font-mono text-[#94A3B8]">
                Food
              </label>
              <input
                id="wh-food"
                type="number"
                min="0"
                value={whFood}
                onChange={(e) => setWhFood(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
            <div>
              <label htmlFor="wh-med" className="block text-[10px] font-mono text-[#94A3B8]">
                Med
              </label>
              <input
                id="wh-med"
                type="number"
                min="0"
                value={whMed}
                onChange={(e) => setWhMed(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
          </div>
          <div className="col-span-2 sm:col-span-6 flex justify-end">
            <button
              type="submit"
              disabled={busyAction !== null}
              className="px-3 py-1.5 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold"
            >
              Register Warehouse &amp; Recalculate
            </button>
          </div>
        </form>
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
              Warehouse Inventory &amp; Stock Adjustment
            </h2>
          </div>
          <span className="text-[11px] font-mono text-[#94A3B8]">Zero-Negative-Stock Enforced</span>
        </div>
        <div role="region" aria-label="Warehouse inventory table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">
                  Warehouse
                </th>
                <th scope="col" className="px-3 py-2">
                  Coordinates
                </th>
                <th scope="col" className="px-3 py-2">
                  Available (W / F / M)
                </th>
                <th scope="col" className="px-3 py-2">
                  Reserved
                </th>
                <th scope="col" className="px-3 py-2">
                  Dispatched
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Manage Stock
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] font-mono tabular-nums">
              {warehouses.map((wh) => {
                const isEditing = editingId === wh.id;
                return (
                  <tr key={wh.id} className="hover:bg-[#161C2A]/50">
                    <td className="px-3 py-2.5 font-sans">
                      <div className="font-semibold text-[#E2E8F0]">{wh.name}</div>
                      <div className="text-[10px] font-mono text-[#64748B]">
                        {wh.id} &bull; {wh.data_source}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-[11px] text-[#94A3B8]">
                      {wh.coordinates.lat.toFixed(4)}, {wh.coordinates.lon.toFixed(4)}
                    </td>
                    <td className="px-3 py-2.5 text-[#4ADE80] font-semibold">
                      {isEditing ? (
                        <div className="flex gap-1">
                          <input
                            aria-label={`Edit water stock for ${wh.name}`}
                            type="number"
                            min="0"
                            value={editStock.water_liters}
                            onChange={(e) =>
                              setEditStock((s) => ({
                                ...s,
                                water_liters: Math.max(0, parseInt(e.target.value, 10) || 0),
                              }))
                            }
                            className="w-20 px-1.5 py-0.5 rounded bg-[#0B0E14] border border-[#232A3B] text-[#E2E8F0]"
                          />
                          <input
                            aria-label={`Edit food stock for ${wh.name}`}
                            type="number"
                            min="0"
                            value={editStock.food_packs}
                            onChange={(e) =>
                              setEditStock((s) => ({
                                ...s,
                                food_packs: Math.max(0, parseInt(e.target.value, 10) || 0),
                              }))
                            }
                            className="w-16 px-1.5 py-0.5 rounded bg-[#0B0E14] border border-[#232A3B] text-[#E2E8F0]"
                          />
                          <input
                            aria-label={`Edit medical stock for ${wh.name}`}
                            type="number"
                            min="0"
                            value={editStock.medical_kits}
                            onChange={(e) =>
                              setEditStock((s) => ({
                                ...s,
                                medical_kits: Math.max(0, parseInt(e.target.value, 10) || 0),
                              }))
                            }
                            className="w-14 px-1.5 py-0.5 rounded bg-[#0B0E14] border border-[#232A3B] text-[#E2E8F0]"
                          />
                        </div>
                      ) : (
                        `${wh.available_stock.water_liters.toLocaleString()}L / ${wh.available_stock.food_packs.toLocaleString()} / ${wh.available_stock.medical_kits}`
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-[#38BDF8]">
                      {wh.reserved_stock.water_liters.toLocaleString()}L /{" "}
                      {wh.reserved_stock.food_packs.toLocaleString()} /{" "}
                      {wh.reserved_stock.medical_kits}
                    </td>
                    <td className="px-3 py-2.5 text-[#E2E8F0]">
                      {wh.dispatched_stock.water_liters.toLocaleString()}L /{" "}
                      {wh.dispatched_stock.food_packs.toLocaleString()} /{" "}
                      {wh.dispatched_stock.medical_kits}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      {isEditing ? (
                        <div className="inline-flex gap-1">
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() => {
                              onUpdateWarehouseStock(wh.id, editStock);
                              setEditingId(null);
                            }}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#EA580C] text-white text-[11px]"
                          >
                            <Save className="w-3 h-3" aria-hidden="true" />
                            <span>Save</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            className="px-2 py-1 rounded bg-[#161C2A] border border-[#232A3B] text-[11px]"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(wh.id);
                            setEditStock({ ...wh.available_stock });
                          }}
                          className="px-2 py-1 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] text-[11px]"
                        >
                          Edit Stock
                        </button>
                      )}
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
