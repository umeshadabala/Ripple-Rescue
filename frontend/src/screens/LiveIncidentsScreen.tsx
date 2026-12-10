import { useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import type { DashboardResponse, DemandWeights } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

interface LiveIncidentsScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onUpdateWeights: (weights: DemandWeights) => void;
}

export function LiveIncidentsScreen({
  data,
  busyAction,
  onUpdateWeights,
}: LiveIncidentsScreenProps) {
  const [selectedId, setSelectedId] = useState<string>(
    data.demand_assessments[0]?.community_id ?? ""
  );
  const [weights, setWeights] = useState<DemandWeights>(data.weights);

  const selectedIncident =
    data.incidents.find((i) => i.id === selectedId) ?? data.incidents[0];
  const selectedAssessment =
    data.demand_assessments.find((a) => a.community_id === selectedIncident?.id) ??
    data.demand_assessments[0];

  const handleWeightChange = (key: keyof DemandWeights, val: number) => {
    setWeights((prev) => ({ ...prev, [key]: val }));
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Incidents Table */}
        <section
          aria-label="Affected Communities and Incident Severity"
          className="xl:col-span-8 bg-[#111622] border border-[#232A3B] rounded overflow-hidden flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Affected Communities &amp; Incident Severity
            </h2>
            <span className="text-[11px] font-mono text-[#94A3B8]">
              {data.incidents.length} Active Sectors (Simulated)
            </span>
          </div>
          <div tabIndex={0} role="region" aria-label="Incident list table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">Community</th>
                  <th scope="col" className="px-3 py-2">Coordinates</th>
                  <th scope="col" className="px-3 py-2 text-right">Population</th>
                  <th scope="col" className="px-3 py-2 text-right">Severity</th>
                  <th scope="col" className="px-3 py-2 text-right">Priority Score</th>
                  <th scope="col" className="px-3 py-2">Tier</th>
                  <th scope="col" className="px-3 py-2">Net Deficit (W / F / M)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] tabular-nums">
                {data.demand_assessments.map((assess) => {
                  const inc = data.incidents.find((i) => i.id === assess.community_id);
                  const isSel = assess.community_id === selectedIncident?.id;
                  return (
                    <tr
                      key={assess.community_id}
                      onClick={() => setSelectedId(assess.community_id)}
                      className={`cursor-pointer transition-colors ${
                        isSel
                          ? "bg-[#161C2A] border-l-2 border-l-[#EA580C]"
                          : "hover:bg-[#161C2A]/50"
                      }`}
                    >
                      <td className="px-3 py-2.5">
                        <div className="font-semibold text-[#E2E8F0]">
                          {assess.community_name}
                        </div>
                        <div className="text-[10px] font-mono text-[#64748B]">
                          {assess.community_id} &bull; {inc?.district}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[11px] text-[#94A3B8]">
                        {inc?.coordinates.lat.toFixed(4)}, {inc?.coordinates.lon.toFixed(4)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono">
                        {assess.population.toLocaleString()}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono">
                        {(assess.severity_score * 100).toFixed(0)}%
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono font-bold text-[#EA580C]">
                        {assess.priority_score}
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge value={assess.priority_tier} />
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[11px] text-[#E2E8F0]">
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

        {/* Configurable Scoring Weights Panel */}
        <section
          aria-label="Configurable Priority Scoring Weights"
          className="xl:col-span-4 bg-[#111622] border border-[#232A3B] rounded flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center gap-2">
            <SlidersHorizontal className="w-3.5 h-3.5 text-[#EA580C]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Demand Agent Scoring Weights
            </h2>
          </div>
          <div className="p-3 space-y-3 text-xs flex-1">
            <p className="text-[#94A3B8]">
              Adjust Demand Assessment Agent weights and recalculate deterministic priority rankings and delivery allocations.
            </p>
            {(
              [
                ["severity_weight", "Incident Severity Weight"],
                ["vulnerability_weight", "Community Vulnerability Weight"],
                ["population_weight", "Affected Population Weight"],
                ["deficit_weight", "Net Supply Deficit Weight"],
              ] as [keyof DemandWeights, string][]
            ).map(([key, label]) => (
              <div key={key} className="space-y-1">
                <div className="flex justify-between font-mono text-[11px]">
                  <label htmlFor={`weight-${key}`} className="text-[#E2E8F0]">
                    {label}
                  </label>
                  <span className="text-[#EA580C] tabular-nums">
                    {weights[key].toFixed(2)}
                  </span>
                </div>
                <input
                  id={`weight-${key}`}
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={weights[key]}
                  onChange={(e) => handleWeightChange(key, parseFloat(e.target.value))}
                  className="w-full accent-[#EA580C]"
                />
              </div>
            ))}
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => onUpdateWeights(weights)}
              className="w-full py-2 px-3 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white font-semibold text-xs transition-colors"
            >
              {busyAction === "weights" ? "Recalculating..." : "Apply Weights & Recalculate"}
            </button>
          </div>
        </section>
      </div>

      {/* Selected Incident Detail Inspector */}
      {selectedIncident && selectedAssessment && (
        <section
          aria-label="Incident Detail Inspector"
          className="bg-[#111622] border border-[#232A3B] rounded p-4 space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#232A3B] pb-3">
            <div>
              <div className="text-[11px] font-mono text-[#94A3B8]">
                {selectedIncident.id} &bull; {selectedIncident.incident_type}
              </div>
              <h3 className="text-base font-semibold text-[#E2E8F0]">
                {selectedIncident.name}
              </h3>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-[#94A3B8]">
                Priority: <strong className="text-[#EA580C]">{selectedAssessment.priority_score}/100</strong>
              </span>
              <StatusBadge value={selectedAssessment.priority_tier} />
            </div>
          </div>

          <p className="text-xs text-[#94A3B8]">{selectedIncident.notes}</p>
          <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 text-xs font-mono text-[#E2E8F0]">
            Rationale: {selectedAssessment.priority_explanation}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="bg-[#0F131C] border border-[#232A3B] rounded p-3">
              <div className="font-mono text-[10px] uppercase text-[#94A3B8]">Drinking Water</div>
              <div className="mt-1 font-mono tabular-nums space-y-0.5">
                <div>Gross Requirement: {selectedAssessment.gross_requirement.water_liters.toLocaleString()} L</div>
                <div>Local Available: {selectedAssessment.available_supplies.water_liters.toLocaleString()} L</div>
                <div className="text-[#EA580C] font-semibold">
                  Net Deficit: {selectedAssessment.net_deficit.water_liters.toLocaleString()} L
                </div>
              </div>
            </div>
            <div className="bg-[#0F131C] border border-[#232A3B] rounded p-3">
              <div className="font-mono text-[10px] uppercase text-[#94A3B8]">Food Ration Packs</div>
              <div className="mt-1 font-mono tabular-nums space-y-0.5">
                <div>Gross Requirement: {selectedAssessment.gross_requirement.food_packs.toLocaleString()}</div>
                <div>Local Available: {selectedAssessment.available_supplies.food_packs.toLocaleString()}</div>
                <div className="text-[#EA580C] font-semibold">
                  Net Deficit: {selectedAssessment.net_deficit.food_packs.toLocaleString()}
                </div>
              </div>
            </div>
            <div className="bg-[#0F131C] border border-[#232A3B] rounded p-3">
              <div className="font-mono text-[10px] uppercase text-[#94A3B8]">Emergency Medical Kits</div>
              <div className="mt-1 font-mono tabular-nums space-y-0.5">
                <div>Gross Requirement: {selectedAssessment.gross_requirement.medical_kits}</div>
                <div>Local Available: {selectedAssessment.available_supplies.medical_kits}</div>
                <div className="text-[#EA580C] font-semibold">
                  Net Deficit: {selectedAssessment.net_deficit.medical_kits}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
