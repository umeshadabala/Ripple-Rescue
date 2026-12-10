import { useEffect, useMemo, useState } from "react";
import L from "leaflet";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import { Filter, Map as MapIcon, Table as TableIcon } from "lucide-react";
import type {
  AffectedCommunity,
  CommunityDemandAssessment,
  DeliveryProposal,
  DisasterFeedStatus,
  EmergencyIncident,
  HazardZone,
  RouteAssessment,
  Vehicle,
  Warehouse,
} from "../types/api";
import { StatusBadge } from "./StatusBadge";

interface TacticalMapProps {
  scenarioName: string;
  emergencyIncidents: EmergencyIncident[];
  incidents: AffectedCommunity[];
  assessments: CommunityDemandAssessment[];
  warehouses: Warehouse[];
  vehicles: Vehicle[];
  hazards: HazardZone[];
  routes: RouteAssessment[];
  deliveries: DeliveryProposal[];
  disasterFeed?: DisasterFeedStatus;
  selectedDeliveryId?: string | null;
}

function createPinIcon(label: string, bg: string, border: string) {
  return L.divIcon({
    className: "rr-map-pin",
    html: `<div style="background:${bg};border:1px solid ${border};color:#fff;font-family:'JetBrains Mono',monospace;font-size:10px;font-weight:700;padding:2px 5px;border-radius:3px;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.6);">${label}</div>`,
    iconSize: [52, 20],
    iconAnchor: [26, 10],
  });
}

function FitBoundsController({ points }: { points: [number, number][] }) {
  const map = useMap();
  const signature = points.map((p) => `${p[0].toFixed(3)},${p[1].toFixed(3)}`).join("|");

  useEffect(() => {
    if (!signature) return;
    const parsed: [number, number][] = signature.split("|").map((pair) => {
      const [lat, lon] = pair.split(",").map(Number);
      return [lat, lon];
    });
    if (parsed.length === 1) {
      map.setView(parsed[0], 11);
      return;
    }
    const bounds = L.latLngBounds(parsed);
    map.fitBounds(bounds, { padding: [36, 36], maxZoom: 12 });
  }, [map, signature]);

  return null;
}

export function TacticalMap({
  scenarioName,
  emergencyIncidents,
  incidents,
  assessments,
  warehouses,
  vehicles,
  hazards,
  routes,
  deliveries,
  disasterFeed,
  selectedDeliveryId,
}: TacticalMapProps) {
  const [viewMode, setViewMode] = useState<"map" | "text">("map");
  const [showFilters, setShowFilters] = useState(false);
  const [layers, setLayers] = useState({
    incidents: true,
    communities: true,
    warehouses: true,
    vehicles: true,
    routes: true,
    hazards: true,
    eonet: false,
  });

  const assessmentMap = useMemo(
    () => new Map(assessments.map((a) => [a.community_id, a])),
    [assessments]
  );

  const deliveryRouteIds = useMemo(() => new Set(deliveries.map((d) => d.route_id)), [deliveries]);

  const selectedRouteId = useMemo(
    () => deliveries.find((d) => d.id === selectedDeliveryId)?.route_id ?? null,
    [deliveries, selectedDeliveryId]
  );

  const fitPoints = useMemo<[number, number][]>(() => {
    const pts: [number, number][] = [];
    for (const i of emergencyIncidents) pts.push([i.coordinates.lat, i.coordinates.lon]);
    for (const c of incidents) pts.push([c.coordinates.lat, c.coordinates.lon]);
    for (const w of warehouses) pts.push([w.coordinates.lat, w.coordinates.lon]);
    return pts;
  }, [emergencyIncidents, incidents, warehouses]);

  const defaultCenter: [number, number] = fitPoints[0] ?? [16.505, 80.64];

  const toggleLayer = (key: keyof typeof layers) => {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <section
      aria-label="Multi-Location Geospatial Operations Map"
      className="bg-[#111622] border border-[#232A3B] rounded flex flex-col overflow-hidden"
    >
      <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapIcon className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wide text-[#E2E8F0]">
            Geospatial Map: {scenarioName}
          </h2>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#0B0E14] border border-[#232A3B] text-[#94A3B8]">
            SIMULATED ASSETS + OSM/OSRM
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setShowFilters((v) => !v)}
            aria-expanded={showFilters}
            className="inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium border bg-[#0F131C] text-[#94A3B8] border-[#232A3B] hover:text-[#E2E8F0]"
          >
            <Filter className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Layers</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode("map")}
            aria-pressed={viewMode === "map"}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium border transition-colors ${
              viewMode === "map"
                ? "bg-[#EA580C] text-white border-[#EA580C]"
                : "bg-[#0F131C] text-[#94A3B8] border-[#232A3B] hover:text-[#E2E8F0]"
            }`}
          >
            <MapIcon className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Map View</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode("text")}
            aria-pressed={viewMode === "text"}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium border transition-colors ${
              viewMode === "text"
                ? "bg-[#EA580C] text-white border-[#EA580C]"
                : "bg-[#0F131C] text-[#94A3B8] border-[#232A3B] hover:text-[#E2E8F0]"
            }`}
          >
            <TableIcon className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Textual Summary</span>
          </button>
        </div>
      </div>

      {showFilters && (
        <div className="px-3 py-2 bg-[#0F131C] border-b border-[#232A3B] flex flex-wrap gap-3 text-[11px] font-mono">
          {(
            [
              ["incidents", "Incidents"],
              ["communities", "Communities"],
              ["warehouses", "Warehouses"],
              ["vehicles", "Fleet (Simulated Pos)"],
              ["routes", "Estimated Routes"],
              ["hazards", "Road Closures"],
              ["eonet", "Public EONET Feed"],
            ] as [keyof typeof layers, string][]
          ).map(([key, label]) => (
            <label key={key} className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={layers[key]}
                onChange={() => toggleLayer(key)}
                className="accent-[#EA580C]"
              />
              <span className="text-[#E2E8F0]">{label}</span>
            </label>
          ))}
        </div>
      )}

      {viewMode === "map" ? (
        <div className="relative h-[400px] w-full">
          <MapContainer
            center={defaultCenter}
            zoom={11}
            scrollWheelZoom={true}
            className="h-full w-full z-0"
          >
            <FitBoundsController points={fitPoints} />
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />

            {layers.hazards &&
              hazards
                .filter((h) => h.active)
                .map((hz) => (
                  <Circle
                    key={hz.id}
                    center={[hz.coordinates.lat, hz.coordinates.lon]}
                    radius={hz.radius_km * 1000}
                    pathOptions={{
                      color: "#DC2626",
                      weight: 2,
                      dashArray: "6 4",
                      fillColor: "#DC2626",
                      fillOpacity: 0.18,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-mono font-bold text-[#F87171]">
                          {hz.id}: {hz.name}
                        </div>
                        <div className="text-[#94A3B8]">
                          Simulated {hz.hazard_type.replace(/_/g, " ")} ({hz.radius_km} km)
                        </div>
                        <p className="text-[#E2E8F0]">{hz.description}</p>
                      </div>
                    </Popup>
                  </Circle>
                ))}

            {layers.routes &&
              routes.map((rt) => {
                const isSelected = rt.route_id === selectedRouteId;
                const isActiveDelivery = deliveryRouteIds.has(rt.route_id);
                const color = rt.intersects_hazard
                  ? "#DC2626"
                  : isSelected
                    ? "#EA580C"
                    : isActiveDelivery
                      ? "#38BDF8"
                      : "#475569";
                const weight = isSelected ? 5 : isActiveDelivery ? 3.5 : 1.5;
                const opacity = isSelected ? 0.95 : isActiveDelivery ? 0.85 : 0.45;

                return (
                  <Polyline
                    key={rt.route_id}
                    positions={rt.geometry_latlon}
                    pathOptions={{
                      color,
                      weight,
                      opacity,
                      dashArray: rt.intersects_hazard
                        ? "5 5"
                        : rt.detour_applied
                          ? "8 4"
                          : undefined,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-mono font-bold text-[#E2E8F0]">
                          {rt.origin_id} &rarr; {rt.destination_id}
                        </div>
                        <div className="font-mono text-[#94A3B8]">
                          {rt.distance_km} km | {rt.duration_minutes} min | {rt.source}
                        </div>
                        <div className="text-[11px] text-[#FBBF24]">
                          Weather Risk: {rt.weather_risk} |{" "}
                          {rt.detour_applied
                            ? "Detour bypass applied."
                            : rt.intersects_hazard
                              ? `Obstructed by ${rt.intersecting_hazard_ids.join(", ")}`
                              : "Clear of simulated closures."}
                        </div>
                        <div className="text-[10px] text-[#64748B]">{rt.safety_disclaimer}</div>
                      </div>
                    </Popup>
                  </Polyline>
                );
              })}

            {layers.warehouses &&
              warehouses.map((wh) => (
                <Marker
                  key={wh.id}
                  position={[wh.coordinates.lat, wh.coordinates.lon]}
                  icon={createPinIcon(wh.id, "#0284C7", "#38BDF8")}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-semibold text-[#38BDF8]">{wh.name}</div>
                      <div className="font-mono text-[11px] text-[#94A3B8]">
                        {wh.coordinates.lat.toFixed(4)}, {wh.coordinates.lon.toFixed(4)}
                      </div>
                      <div className="font-mono text-[11px]">
                        Avail: {wh.available_stock.water_liters.toLocaleString()}L water,{" "}
                        {wh.available_stock.food_packs.toLocaleString()} food,{" "}
                        {wh.available_stock.medical_kits} med
                      </div>
                      <div className="font-mono text-[11px] text-[#94A3B8]">
                        Reserved: {wh.reserved_stock.water_liters.toLocaleString()}L | Dispatched:{" "}
                        {wh.dispatched_stock.water_liters.toLocaleString()}L
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

            {layers.incidents &&
              emergencyIncidents.map((ei) => (
                <Marker
                  key={ei.id}
                  position={[ei.coordinates.lat, ei.coordinates.lon]}
                  icon={createPinIcon(ei.id, "#B91C1C", "#FCA5A5")}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-semibold text-[#FCA5A5]">
                        {ei.id}: {ei.title}
                      </div>
                      <div className="font-mono text-[11px] text-[#94A3B8]">
                        {ei.location_name}, {ei.country} | Status: {ei.status}
                      </div>
                      <div className="font-mono text-[11px]">
                        Pop: {ei.affected_population.toLocaleString()} | Severity:{" "}
                        {(ei.severity_score * 100).toFixed(0)}%
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

            {layers.communities &&
              incidents.map((inc) => {
                const assess = assessmentMap.get(inc.id);
                const isCritical = (assess?.priority_tier ?? "HIGH") === "CRITICAL";
                const stroke = isCritical ? "#DC2626" : "#EA580C";
                return (
                  <CircleMarker
                    key={inc.id}
                    center={[inc.coordinates.lat, inc.coordinates.lon]}
                    radius={9}
                    pathOptions={{
                      color: stroke,
                      weight: 2,
                      fillColor: stroke,
                      fillOpacity: 0.35,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-semibold text-[#E2E8F0]">
                          {inc.id}: {inc.name}
                        </div>
                        <div className="font-mono text-[11px] text-[#94A3B8]">
                          Incident: {inc.incident_id} | Pop: {inc.population.toLocaleString()} |
                          Priority: {assess?.priority_score ?? "-"} / 100
                        </div>
                        {assess && (
                          <div className="font-mono text-[11px] text-[#FB923C]">
                            Deficit: {assess.net_deficit.water_liters.toLocaleString()}L water,{" "}
                            {assess.net_deficit.food_packs.toLocaleString()} food,{" "}
                            {assess.net_deficit.medical_kits} med
                          </div>
                        )}
                      </div>
                    </Popup>
                  </CircleMarker>
                );
              })}

            {layers.vehicles &&
              vehicles.map((veh) => {
                const bg =
                  veh.status === "UNAVAILABLE"
                    ? "#7F1D1D"
                    : veh.status === "EN_ROUTE"
                      ? "#EA580C"
                      : veh.status === "ASSIGNED"
                        ? "#0369A1"
                        : "#15803D";
                const border = veh.status === "UNAVAILABLE" ? "#DC2626" : "#E2E8F0";
                return (
                  <Marker
                    key={veh.id}
                    position={[veh.coordinates.lat, veh.coordinates.lon]}
                    icon={createPinIcon(veh.id, bg, border)}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-semibold text-[#E2E8F0]">{veh.callsign}</div>
                        <div className="font-mono text-[11px] text-[#94A3B8]">
                          {veh.status} | {veh.capacity_kg.toLocaleString()} kg | Driver:{" "}
                          {veh.driver_name}
                        </div>
                        <div className="font-mono text-[10px] text-[#64748B]">
                          Position mode: {veh.tracking_mode}
                        </div>
                        {veh.breakdown_reason && (
                          <div className="text-[11px] text-[#F87171]">
                            Note: {veh.breakdown_reason}
                          </div>
                        )}
                      </div>
                    </Popup>
                  </Marker>
                );
              })}

            {layers.eonet &&
              disasterFeed?.items
                .filter((ev) => ev.coordinates !== null)
                .map((ev) => (
                  <CircleMarker
                    key={ev.id}
                    center={[ev.coordinates!.lat, ev.coordinates!.lon]}
                    radius={7}
                    pathOptions={{
                      color: "#FBBF24",
                      weight: 2,
                      fillColor: "#FBBF24",
                      fillOpacity: 0.4,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-semibold text-[#FBBF24]">{ev.title}</div>
                        <div className="font-mono text-[10px] text-[#94A3B8]">
                          {ev.category} &bull; {ev.source}
                        </div>
                      </div>
                    </Popup>
                  </CircleMarker>
                ))}
          </MapContainer>

          <div className="absolute bottom-3 left-3 z-[400] bg-[#111622] border border-[#232A3B] rounded px-2.5 py-2 text-[10px] font-mono space-y-1">
            <div className="text-[#94A3B8] uppercase font-semibold mb-1">Map Legend</div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-sm bg-[#B91C1C] inline-block" />
              <span>Emergency Incident</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#DC2626] inline-block" />
              <span>Affected Community / Closure</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-sm bg-[#0284C7] inline-block" />
              <span>Warehouse Depot</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-sm bg-[#15803D] inline-block" />
              <span>Fleet Unit (Simulated Pos)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-4 h-0.5 bg-[#38BDF8] inline-block" />
              <span>Estimated Route (OSRM/Fallback)</span>
            </div>
          </div>
        </div>
      ) : (
        <div
          role="region"
          aria-label="Geospatial Textual Alternative Summary"
          className="p-3 overflow-x-auto max-h-[400px] overflow-y-auto space-y-3"
        >
          <p className="text-xs text-[#94A3B8]">
            Accessible textual coordinate and estimated corridor summary for {scenarioName}.
          </p>
          <table className="w-full text-left border-collapse text-xs">
            <caption className="sr-only">Evaluated delivery corridors and active hazards</caption>
            <thead>
              <tr className="bg-[#161C2A] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">
                  Corridor
                </th>
                <th scope="col" className="px-3 py-2">
                  Distance
                </th>
                <th scope="col" className="px-3 py-2">
                  Est. ETA
                </th>
                <th scope="col" className="px-3 py-2">
                  Source
                </th>
                <th scope="col" className="px-3 py-2">
                  Wx Risk
                </th>
                <th scope="col" className="px-3 py-2">
                  Status
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] font-mono tabular-nums">
              {routes.map((rt) => (
                <tr key={rt.route_id} className="hover:bg-[#161C2A]/60">
                  <td className="px-3 py-2 text-[#E2E8F0]">
                    {rt.origin_name} &rarr; {rt.destination_name}
                  </td>
                  <td className="px-3 py-2">{rt.distance_km} km</td>
                  <td className="px-3 py-2">{rt.duration_minutes} min</td>
                  <td className="px-3 py-2 text-[#94A3B8]">{rt.source}</td>
                  <td className="px-3 py-2">
                    <StatusBadge value={rt.weather_risk} />
                  </td>
                  <td className="px-3 py-2">
                    <StatusBadge
                      value={
                        rt.intersects_hazard ? "CRITICAL" : rt.detour_applied ? "HIGH" : "AVAILABLE"
                      }
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
