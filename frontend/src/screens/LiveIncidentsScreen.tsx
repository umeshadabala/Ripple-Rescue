import { useCallback, useEffect, useState } from "react";
import { Download, FileUp, PlusCircle, SlidersHorizontal } from "lucide-react";
import { apiClient } from "../api/client";
import type {
  DashboardResponse,
  DemandWeights,
  GeocodedLocation,
  IncidentDocumentRecord,
  IncidentLifecycleStatus,
} from "../types/api";
import { LocationSearchInput } from "../components/LocationSearchInput";
import { StatusBadge } from "../components/StatusBadge";

interface LiveIncidentsScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onUpdateWeights: (weights: DemandWeights) => void;
  onCreateIncident: (payload: {
    title: string;
    incident_type: string;
    location_name: string;
    region: string;
    country: string;
    coordinates: { lat: number; lon: number };
    severity_score: number;
    affected_population: number;
    notes: string;
  }) => void;
  onUpdateIncident: (
    id: string,
    payload: { severity_score?: number; status?: IncidentLifecycleStatus }
  ) => void;
  onCreateCommunity: (payload: {
    incident_id: string;
    name: string;
    district: string;
    coordinates: { lat: number; lon: number };
    population: number;
    severity_score: number;
    vulnerability_index: number;
  }) => void;
}

export function LiveIncidentsScreen({
  data,
  busyAction,
  onUpdateWeights,
  onCreateIncident,
  onUpdateIncident,
  onCreateCommunity,
}: LiveIncidentsScreenProps) {
  const [selectedId, setSelectedId] = useState<string>(
    data.demand_assessments[0]?.community_id ?? ""
  );
  const [weights, setWeights] = useState<DemandWeights>(data.weights);

  // New Incident form state
  const [incTitle, setIncTitle] = useState("");
  const [incType, setIncType] = useState("Flood Emergency");
  const [incLocation, setIncLocation] = useState("");
  const [incRegion, setIncRegion] = useState("");
  const [incCountry, setIncCountry] = useState("");
  const [incLat, setIncLat] = useState("13.0827");
  const [incLon, setIncLon] = useState("80.2707");
  const [incSeverity, setIncSeverity] = useState("0.85");
  const [incPop, setIncPop] = useState("4500");
  const [incNotes, setIncNotes] = useState("");
  const [incError, setIncError] = useState<string | null>(null);

  // Add Community form state
  const [commIncidentId, setCommIncidentId] = useState(data.emergency_incidents[0]?.id ?? "");
  const [commName, setCommName] = useState("");
  const [commLat, setCommLat] = useState("16.5100");
  const [commLon, setCommLon] = useState("80.6200");
  const [commPop, setCommPop] = useState("2200");
  const [commSeverity, setCommSeverity] = useState("0.80");

  // Incident document vault state (Cloud Storage)
  const [docIncidentId, setDocIncidentId] = useState(data.emergency_incidents[0]?.id ?? "");
  const [documents, setDocuments] = useState<IncidentDocumentRecord[]>([]);
  const [docBusy, setDocBusy] = useState(false);
  const [docMessage, setDocMessage] = useState<string | null>(null);
  const [docError, setDocError] = useState<string | null>(null);

  const loadDocuments = useCallback(async (incId: string) => {
    if (!incId) return;
    try {
      const res = await apiClient.listDocuments(incId);
      if (Array.isArray(res?.documents)) {
        setDocuments(res.documents);
      }
    } catch {
      // Optional vault endpoint when running in isolated mock tests
    }
  }, []);

  useEffect(() => {
    if (docIncidentId) {
      void loadDocuments(docIncidentId);
    }
  }, [docIncidentId, loadDocuments]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !docIncidentId) return;
    setDocBusy(true);
    setDocError(null);
    setDocMessage(null);
    try {
      const uploaded = await apiClient.uploadDocument(docIncidentId, file);
      setDocuments((prev) => [uploaded, ...prev]);
      setDocMessage(`Stored '${uploaded.filename}' via ${uploaded.storage_backend}.`);
    } catch (err) {
      setDocError(err instanceof Error ? err.message : "Document upload rejected.");
    } finally {
      setDocBusy(false);
      e.target.value = "";
    }
  };

  const selectedIncident = data.incidents.find((i) => i.id === selectedId) ?? data.incidents[0];
  const selectedAssessment =
    data.demand_assessments.find((a) => a.community_id === selectedIncident?.id) ??
    data.demand_assessments[0];

  const handleGeocodeSelect = (loc: GeocodedLocation) => {
    setIncLocation(loc.name);
    setIncRegion(loc.admin1 || loc.name);
    setIncCountry(loc.country || "Unknown");
    setIncLat(loc.coordinates.lat.toFixed(4));
    setIncLon(loc.coordinates.lon.toFixed(4));
    if (!incTitle.trim()) {
      setIncTitle(`${loc.name} Emergency Response`);
    }
  };

  const submitNewIncident = (e: React.FormEvent) => {
    e.preventDefault();
    const lat = parseFloat(incLat);
    const lon = parseFloat(incLon);
    const sev = parseFloat(incSeverity);
    const pop = parseInt(incPop, 10);
    if (
      incTitle.trim().length < 3 ||
      incLocation.trim().length < 2 ||
      Number.isNaN(lat) ||
      lat < -90 ||
      lat > 90 ||
      Number.isNaN(lon) ||
      lon < -180 ||
      lon > 180 ||
      Number.isNaN(sev) ||
      sev < 0.05 ||
      sev > 1 ||
      Number.isNaN(pop) ||
      pop < 1
    ) {
      setIncError(
        "Enter valid title, location, coordinates (-90..90, -180..180), severity (0.05..1), and population."
      );
      return;
    }
    setIncError(null);
    onCreateIncident({
      title: incTitle.trim(),
      incident_type: incType.trim() || "Disaster",
      location_name: incLocation.trim(),
      region: incRegion.trim(),
      country: incCountry.trim(),
      coordinates: { lat, lon },
      severity_score: sev,
      affected_population: pop,
      notes: incNotes.trim(),
    });
    setIncTitle("");
    setIncNotes("");
  };

  return (
    <div className="space-y-4">
      {/* Top Row: Create Multi-Location Incident + Add Community */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <section
          aria-label="Create Emergency Incident"
          className="xl:col-span-7 bg-[#111622] border border-[#232A3B] rounded p-3.5 space-y-3"
        >
          <div className="flex items-center gap-2 border-b border-[#232A3B] pb-2">
            <PlusCircle className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Create Multi-Location Emergency Incident
            </h2>
          </div>

          <LocationSearchInput
            idPrefix="incident"
            label="Search Any Global City / District (Geocoding)"
            onSelect={handleGeocodeSelect}
          />

          <form
            onSubmit={submitNewIncident}
            className="grid grid-cols-1 sm:grid-cols-4 gap-2 text-xs"
          >
            <div className="sm:col-span-2">
              <label htmlFor="inc-title" className="block text-[10px] font-mono text-[#94A3B8]">
                Incident Title
              </label>
              <input
                id="inc-title"
                type="text"
                required
                value={incTitle}
                onChange={(e) => setIncTitle(e.target.value)}
                placeholder="e.g., Chennai Coastal Flooding"
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
              />
            </div>
            <div>
              <label htmlFor="inc-loc" className="block text-[10px] font-mono text-[#94A3B8]">
                Location Name
              </label>
              <input
                id="inc-loc"
                type="text"
                required
                value={incLocation}
                onChange={(e) => setIncLocation(e.target.value)}
                placeholder="Chennai"
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
              />
            </div>
            <div>
              <label htmlFor="inc-type" className="block text-[10px] font-mono text-[#94A3B8]">
                Hazard Type
              </label>
              <input
                id="inc-type"
                type="text"
                required
                value={incType}
                onChange={(e) => setIncType(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
              />
            </div>

            <div>
              <label htmlFor="inc-lat" className="block text-[10px] font-mono text-[#94A3B8]">
                Latitude
              </label>
              <input
                id="inc-lat"
                type="number"
                step="0.0001"
                required
                value={incLat}
                onChange={(e) => setIncLat(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
            <div>
              <label htmlFor="inc-lon" className="block text-[10px] font-mono text-[#94A3B8]">
                Longitude
              </label>
              <input
                id="inc-lon"
                type="number"
                step="0.0001"
                required
                value={incLon}
                onChange={(e) => setIncLon(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
            <div>
              <label htmlFor="inc-sev" className="block text-[10px] font-mono text-[#94A3B8]">
                Severity (0.05-1.0)
              </label>
              <input
                id="inc-sev"
                type="number"
                step="0.05"
                min="0.05"
                max="1.0"
                required
                value={incSeverity}
                onChange={(e) => setIncSeverity(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>
            <div>
              <label htmlFor="inc-pop" className="block text-[10px] font-mono text-[#94A3B8]">
                Affected Pop.
              </label>
              <input
                id="inc-pop"
                type="number"
                min="1"
                required
                value={incPop}
                onChange={(e) => setIncPop(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
              />
            </div>

            {incError && (
              <p className="sm:col-span-4 text-[11px] font-mono text-[#F87171]">{incError}</p>
            )}

            <div className="sm:col-span-4 flex justify-end pt-1">
              <button
                type="submit"
                disabled={busyAction !== null}
                className="px-3 py-1.5 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold text-xs"
              >
                Create Incident &amp; Run 9-Agent Pipeline
              </button>
            </div>
          </form>
        </section>

        {/* Add Affected Community + Scoring Weights */}
        <section
          aria-label="Add Community and Weights"
          className="xl:col-span-5 bg-[#111622] border border-[#232A3B] rounded p-3.5 space-y-3"
        >
          <div className="flex items-center gap-2 border-b border-[#232A3B] pb-2">
            <SlidersHorizontal className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Add Community Sector &amp; Scoring Weights
            </h2>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const lat = parseFloat(commLat);
              const lon = parseFloat(commLon);
              const pop = parseInt(commPop, 10);
              const sev = parseFloat(commSeverity);
              if (commName.trim() && commIncidentId && !Number.isNaN(lat) && !Number.isNaN(lon)) {
                onCreateCommunity({
                  incident_id: commIncidentId,
                  name: commName.trim(),
                  district: "Operator Added",
                  coordinates: { lat, lon },
                  population: pop,
                  severity_score: sev,
                  vulnerability_index: 0.75,
                });
                setCommName("");
              }
            }}
            className="grid grid-cols-2 gap-2 text-xs border-b border-[#232A3B] pb-3"
          >
            <div>
              <label htmlFor="comm-inc" className="block text-[10px] font-mono text-[#94A3B8]">
                Parent Incident
              </label>
              <select
                id="comm-inc"
                value={commIncidentId}
                onChange={(e) => setCommIncidentId(e.target.value)}
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
              >
                {data.emergency_incidents.map((ei) => (
                  <option key={ei.id} value={ei.id}>
                    {ei.id}: {ei.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="comm-name" className="block text-[10px] font-mono text-[#94A3B8]">
                Community Name
              </label>
              <input
                id="comm-name"
                type="text"
                required
                value={commName}
                onChange={(e) => setCommName(e.target.value)}
                placeholder="Ward / Evac Camp"
                className="w-full px-2 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B]"
              />
            </div>
            <div className="grid grid-cols-2 gap-1">
              <div>
                <label htmlFor="comm-lat" className="block text-[10px] font-mono text-[#94A3B8]">
                  Lat
                </label>
                <input
                  id="comm-lat"
                  type="number"
                  step="0.0001"
                  value={commLat}
                  onChange={(e) => setCommLat(e.target.value)}
                  className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
                />
              </div>
              <div>
                <label htmlFor="comm-lon" className="block text-[10px] font-mono text-[#94A3B8]">
                  Lon
                </label>
                <input
                  id="comm-lon"
                  type="number"
                  step="0.0001"
                  value={commLon}
                  onChange={(e) => setCommLon(e.target.value)}
                  className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-1">
              <div>
                <label htmlFor="comm-pop" className="block text-[10px] font-mono text-[#94A3B8]">
                  Pop
                </label>
                <input
                  id="comm-pop"
                  type="number"
                  min="1"
                  value={commPop}
                  onChange={(e) => setCommPop(e.target.value)}
                  className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
                />
              </div>
              <div>
                <label htmlFor="comm-sev" className="block text-[10px] font-mono text-[#94A3B8]">
                  Severity
                </label>
                <input
                  id="comm-sev"
                  type="number"
                  step="0.05"
                  min="0.05"
                  max="1"
                  value={commSeverity}
                  onChange={(e) => setCommSeverity(e.target.value)}
                  className="w-full px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={busyAction !== null}
              className="col-span-2 py-1.5 rounded bg-[#161C2A] hover:bg-[#1E2638] border border-[#232A3B] font-medium"
            >
              Add Affected Community
            </button>
          </form>

          {/* Compact Weight Sliders */}
          <div className="space-y-1.5 text-xs">
            {(
              [
                ["severity_weight", "Severity Weight"],
                ["vulnerability_weight", "Vulnerability Weight"],
                ["population_weight", "Population Weight"],
                ["deficit_weight", "Supply Deficit Weight"],
              ] as [keyof DemandWeights, string][]
            ).map(([key, label]) => (
              <div key={key} className="flex items-center gap-2">
                <label htmlFor={`w-${key}`} className="w-36 font-mono text-[11px] text-[#94A3B8]">
                  {label}
                </label>
                <input
                  id={`w-${key}`}
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={weights[key]}
                  onChange={(e) =>
                    setWeights((prev) => ({ ...prev, [key]: parseFloat(e.target.value) }))
                  }
                  className="flex-1 accent-[#EA580C]"
                />
                <span className="w-9 text-right font-mono text-[11px] text-[#EA580C] tabular-nums">
                  {weights[key].toFixed(2)}
                </span>
              </div>
            ))}
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => onUpdateWeights(weights)}
              className="w-full py-1.5 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold text-xs"
            >
              Apply Scoring Weights &amp; Recalculate
            </button>
          </div>
        </section>
      </div>

      {/* Emergency Incidents Registry */}
      <section
        aria-label="Top-Level Emergency Incidents"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
            Active Emergency Incidents ({data.emergency_incidents.length})
          </h2>
          <span className="text-[11px] font-mono text-[#94A3B8]">
            Weather &amp; Hazard Exposure Assessed
          </span>
        </div>
        <div role="region" aria-label="Emergency incidents table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">
                  Incident
                </th>
                <th scope="col" className="px-3 py-2">
                  Location / Country
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Pop.
                </th>
                <th scope="col" className="px-3 py-2">
                  Base &rarr; Adjusted Sev
                </th>
                <th scope="col" className="px-3 py-2">
                  Status
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Controls
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] tabular-nums">
              {data.emergency_incidents.map((inc) => {
                const exp = data.incident_assessments.find((e) => e.incident_id === inc.id);
                return (
                  <tr key={inc.id} className="hover:bg-[#161C2A]/50">
                    <td className="px-3 py-2">
                      <div className="font-semibold text-[#E2E8F0]">{inc.title}</div>
                      <div className="text-[10px] font-mono text-[#64748B]">
                        {inc.id} &bull; {inc.incident_type} &bull; {inc.data_source}
                      </div>
                    </td>
                    <td className="px-3 py-2 text-[#94A3B8]">
                      {inc.location_name}, {inc.country}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      {inc.affected_population.toLocaleString()}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px]">
                      {(inc.severity_score * 100).toFixed(0)}% &rarr;{" "}
                      <span className="text-[#EA580C]">
                        {exp
                          ? `${(exp.adjusted_severity * 100).toFixed(0)}% (${exp.weather_risk})`
                          : "--"}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge value={inc.status} />
                    </td>
                    <td className="px-3 py-2 text-right">
                      <div className="inline-flex gap-1">
                        <button
                          type="button"
                          disabled={busyAction !== null}
                          onClick={() =>
                            onUpdateIncident(inc.id, {
                              severity_score: Math.min(
                                1.0,
                                Number((inc.severity_score + 0.05).toFixed(2))
                              ),
                            })
                          }
                          className="px-2 py-0.5 rounded bg-[#161C2A] border border-[#232A3B] text-[10px] font-mono hover:bg-[#1E2638]"
                        >
                          +5% Sev
                        </button>
                        <button
                          type="button"
                          disabled={busyAction !== null}
                          onClick={() =>
                            onUpdateIncident(inc.id, {
                              status: inc.status === "ACTIVE" ? "MONITORING" : "ACTIVE",
                            })
                          }
                          className="px-2 py-0.5 rounded bg-[#161C2A] border border-[#232A3B] text-[10px] font-mono hover:bg-[#1E2638]"
                        >
                          Toggle Status
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Affected Communities Priority Table */}
      <section
        aria-label="Affected Communities Demand Ranking"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
            Affected Communities &amp; Demand Forecast ({data.demand_assessments.length})
          </h2>
          <span className="text-[11px] font-mono text-[#94A3B8]">
            Click a row to inspect breakdown
          </span>
        </div>
        <div role="region" aria-label="Community demand table" className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                <th scope="col" className="px-3 py-2">
                  Community
                </th>
                <th scope="col" className="px-3 py-2">
                  Incident
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Pop.
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Priority
                </th>
                <th scope="col" className="px-3 py-2">
                  Tier
                </th>
                <th scope="col" className="px-3 py-2">
                  Net Deficit (W / F / M)
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232A3B] tabular-nums">
              {data.demand_assessments.map((assess) => {
                const isSel = assess.community_id === selectedIncident?.id;
                return (
                  <tr
                    key={assess.community_id}
                    onClick={() => setSelectedId(assess.community_id)}
                    className={`cursor-pointer ${
                      isSel ? "bg-[#161C2A] border-l-2 border-l-[#EA580C]" : "hover:bg-[#161C2A]/50"
                    }`}
                  >
                    <td className="px-3 py-2 font-semibold text-[#E2E8F0]">
                      {assess.community_name}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-[#94A3B8]">
                      {assess.incident_id}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      {assess.population.toLocaleString()}
                    </td>
                    <td className="px-3 py-2 text-right font-mono font-bold text-[#EA580C]">
                      {assess.priority_score}
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge value={assess.priority_tier} />
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px]">
                      {assess.net_deficit.water_liters.toLocaleString()}L /{" "}
                      {assess.net_deficit.food_packs.toLocaleString()} /{" "}
                      {assess.net_deficit.medical_kits}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {selectedAssessment && (
        <section
          aria-label="Community Priority Rationale"
          className="bg-[#111622] border border-[#232A3B] rounded p-3 text-xs space-y-1.5"
        >
          <div className="font-mono text-[11px] text-[#EA580C] uppercase">
            Selected Sector Rationale: {selectedAssessment.community_name}
          </div>
          <p className="font-mono text-[#E2E8F0]">{selectedAssessment.priority_explanation}</p>
        </section>
      )}

      {/* Incident Documents Vault (Cloud Storage / Private Fallback) */}
      <section
        aria-label="Incident Evidence Documents"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileUp className="w-4 h-4 text-[#38BDF8]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Incident Reports &amp; Evidence Vault (Cloud Storage)
            </h2>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <select
              aria-label="Incident for evidence documents"
              value={docIncidentId}
              onChange={(e) => setDocIncidentId(e.target.value)}
              className="px-2 py-1 rounded bg-[#0B0E14] border border-[#232A3B] font-mono text-[11px]"
            >
              {data.emergency_incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.id} — {inc.location_name}
                </option>
              ))}
            </select>
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#EA580C] hover:bg-[#C2410C] text-white text-[11px] font-semibold cursor-pointer">
              <span>{docBusy ? "Uploading..." : "Upload Evidence"}</span>
              <input
                type="file"
                aria-label="Upload incident document"
                accept=".txt,.csv,.json,.pdf,.png,.jpg,.jpeg,text/plain,text/csv,application/json,application/pdf,image/png,image/jpeg"
                disabled={docBusy || !docIncidentId}
                onChange={(e) => void handleFileUpload(e)}
                className="sr-only"
              />
            </label>
          </div>
        </div>
        <div className="p-3 space-y-2 text-xs">
          {docError && (
            <div role="alert" className="text-[#F87171] font-mono text-[11px]">
              {docError}
            </div>
          )}
          {docMessage && <div className="text-[#4ADE80] font-mono text-[11px]">{docMessage}</div>}
          {documents.length === 0 ? (
            <div className="text-[#94A3B8] text-[11px]">
              No documents attached for this incident. Allowed: TXT, CSV, JSON, PDF, PNG, JPG (max 5
              MiB, stored privately with V4 signed URLs when GCS is configured).
            </div>
          ) : (
            <ul className="space-y-1.5">
              {documents.map((doc) => (
                <li
                  key={doc.document_id}
                  className="bg-[#0F131C] border border-[#232A3B] rounded px-3 py-2 flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-mono text-[11px] text-[#E2E8F0]">
                      {doc.filename}{" "}
                      <span className="text-[#64748B]">
                        ({doc.content_type}, {(doc.size_bytes / 1024).toFixed(1)} KB)
                      </span>
                    </div>
                    <div className="text-[10px] font-mono text-[#64748B]">
                      {doc.storage_backend} &bull; uploaded by {doc.uploaded_by}
                    </div>
                  </div>
                  <a
                    href={doc.signed_url ?? apiClient.getDocumentDownloadUrl(doc.document_id)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#161C2A] border border-[#232A3B] text-[11px] text-[#38BDF8] hover:underline"
                  >
                    <Download className="w-3 h-3" aria-hidden="true" />
                    <span>Download</span>
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}
