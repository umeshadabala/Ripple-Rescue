import { useEffect, useState } from "react";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Cloud,
  CloudRain,
  Cpu,
  FileText,
  History,
  Network,
} from "lucide-react";
import { apiClient } from "../api/client";
import type { AuditLogEntry, DashboardResponse, GCPStatusResponse } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

interface AgentNetworkScreenProps {
  data: DashboardResponse;
  busyAction: string | null;
  onRunPipeline: () => void;
}

export function AgentNetworkScreen({ data, busyAction, onRunPipeline }: AgentNetworkScreenProps) {
  const { agents, timeline, briefing, weather, pipeline_duration_ms, run_history, audit_log } =
    data;
  const [gcpStatus, setGcpStatus] = useState<GCPStatusResponse | null>(null);
  const [auditOffset, setAuditOffset] = useState(0);
  const [pagedAudit, setPagedAudit] = useState<AuditLogEntry[] | null>(null);
  const [auditTotal, setAuditTotal] = useState(audit_log.length);
  const AUDIT_PAGE_SIZE = 8;

  useEffect(() => {
    let active = true;
    apiClient
      .getGcpStatus()
      .then((res) => {
        if (active && Array.isArray(res?.services)) setGcpStatus(res);
      })
      .catch(() => {
        // Ignore in isolated component tests without GCP endpoint mock
      });
    return () => {
      active = false;
    };
  }, [data.simulation_tick]);

  useEffect(() => {
    let active = true;
    fetch(`/api/audit-logs?limit=${AUDIT_PAGE_SIZE}&offset=${auditOffset}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((res) => {
        if (active && res && Array.isArray(res.items)) {
          setPagedAudit(res.items);
          setAuditTotal(Number(res.total ?? res.items.length));
        }
      })
      .catch(() => {
        // Fallback to local slice
      });
    return () => {
      active = false;
    };
  }, [auditOffset, data.simulation_tick, audit_log.length]);

  const displayedAudit = pagedAudit ?? audit_log.slice(auditOffset, auditOffset + AUDIT_PAGE_SIZE);
  const effectiveTotal = pagedAudit ? auditTotal : audit_log.length;

  return (
    <div className="space-y-4">
      {/* 9-Stage Orchestration Pipeline Flow */}
      <section
        aria-label="9-Agent Deterministic Orchestration Pipeline"
        className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
      >
        <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Network className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              EmergencyOrchestrator 9-Agent Dependency Pipeline
            </h2>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-[11px] font-mono text-[#4ADE80] tabular-nums">
              Total Pipeline: {pipeline_duration_ms.toFixed(1)} ms
            </span>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={onRunPipeline}
              className="px-2.5 py-1 rounded bg-[#EA580C] hover:bg-[#C2410C] disabled:opacity-50 text-white text-[11px] font-semibold"
            >
              Run Orchestrator Sequence
            </button>
          </div>
        </div>

        <div className="p-3 overflow-x-auto">
          <div className="flex items-center gap-2 min-w-max">
            {timeline.map((evt, idx) => (
              <div key={evt.event_id} className="flex items-center gap-2">
                <div className="w-40 bg-[#0F131C] border border-[#232A3B] rounded p-2 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono text-[#64748B]">{evt.stage}</span>
                    <StatusBadge value={evt.status} />
                  </div>
                  <div className="text-xs font-medium text-[#E2E8F0] truncate">
                    {evt.agent_name}
                  </div>
                  <div className="text-[10px] font-mono text-[#94A3B8] tabular-nums">
                    {evt.duration_ms.toFixed(1)} ms
                  </div>
                </div>
                {idx < timeline.length - 1 && (
                  <ArrowRight className="w-3.5 h-3.5 text-[#64748B] shrink-0" aria-hidden="true" />
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 9 Specialist Agent Cards (3x3 Grid) */}
      <section aria-label="Nine Specialist Agents">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {agents.map((ag) => (
            <article
              key={ag.agent_id}
              className="bg-[#111622] border border-[#232A3B] rounded p-3.5 flex flex-col gap-2"
            >
              <div className="flex items-start justify-between gap-2 border-b border-[#232A3B] pb-2">
                <div>
                  <div className="text-[10px] font-mono text-[#EA580C]">
                    {ag.agent_id} &bull; {ag.stage_code} &bull; {ag.attempts} attempt(s)
                  </div>
                  <h3 className="text-sm font-semibold text-[#E2E8F0]">{ag.agent_name}</h3>
                </div>
                <StatusBadge value={ag.status} />
              </div>

              <p className="text-[11px] text-[#94A3B8]">{ag.responsibility}</p>

              <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2 text-[11px] font-mono space-y-1 tabular-nums">
                <div className="flex justify-between gap-2">
                  <span className="text-[#64748B]">Sources:</span>
                  <span className="text-[#38BDF8] truncate">
                    {ag.data_sources_used.join(", ") || ag.source}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#64748B]">Confidence / Time:</span>
                  <span className="text-[#E2E8F0]">
                    {(ag.confidence * 100).toFixed(0)}% &bull; {ag.duration_ms.toFixed(1)} ms
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#64748B]">Last Run:</span>
                  <span className="text-[#94A3B8]">{ag.last_execution_time.slice(11, 19)} UTC</span>
                </div>
              </div>

              <div className="text-xs text-[#E2E8F0] bg-[#0B0E14] border border-[#232A3B] rounded p-2">
                {ag.explanation}
              </div>

              {ag.warnings.length > 0 && (
                <div className="text-[11px] font-mono text-[#FBBF24] bg-[#D97706]/10 border border-[#D97706]/30 rounded p-2 space-y-0.5">
                  {ag.warnings.map((w, i) => (
                    <div key={i}>{w}</div>
                  ))}
                </div>
              )}

              <details className="text-[11px]">
                <summary className="cursor-pointer font-mono text-[#94A3B8] hover:text-[#E2E8F0]">
                  Inspect Inputs &amp; Outputs JSON
                </summary>
                <pre className="mt-1.5 p-2 rounded bg-[#0B0E14] border border-[#232A3B] overflow-x-auto font-mono text-[10px] text-[#94A3B8]">
                  {JSON.stringify(
                    { inputs: ag.inputs_summary, outputs: ag.outputs_summary, errors: ag.errors },
                    null,
                    2
                  )}
                </pre>
              </details>
            </article>
          ))}
        </div>
      </section>

      {/* Weather Intelligence + Operational Briefing */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <section
          aria-label="Open-Meteo Weather Intelligence"
          className="xl:col-span-6 bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CloudRain className="w-4 h-4 text-[#38BDF8]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Coordinate Weather Intelligence
              </h2>
            </div>
            <span className="text-[10px] font-mono text-[#94A3B8]">
              Open-Meteo / Honest Stale &amp; Fallback Tagging
            </span>
          </div>
          <div role="region" aria-label="Weather observations table" className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#0F131C] text-[#94A3B8] font-mono text-[10px] uppercase border-b border-[#232A3B]">
                  <th scope="col" className="px-3 py-2">
                    Location
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Conditions &amp; Hazards
                  </th>
                  <th scope="col" className="px-3 py-2 text-right">
                    Precip / Wind
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Risk
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Source / Sync
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#232A3B] font-mono tabular-nums">
                {weather.map((w, idx) => (
                  <tr key={`${w.location_name}-${idx}`}>
                    <td className="px-3 py-2 font-sans font-medium text-[#E2E8F0]">
                      {w.location_name}
                    </td>
                    <td className="px-3 py-2 text-[11px] text-[#94A3B8]">
                      <div>
                        {w.weather_summary} ({w.temperature_c}&deg;C)
                      </div>
                      {w.hazards_detected.length > 0 && (
                        <div className="text-[10px] text-[#FBBF24]">
                          {w.hazards_detected.join(", ")}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right text-[11px]">
                      {w.precipitation_mm} mm / {w.wind_speed_kmh} km/h
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge value={w.risk_level} />
                    </td>
                    <td className="px-3 py-2 text-[10px]">
                      <div className="text-[#38BDF8]">{w.source}</div>
                      <div className="text-[#64748B]">
                        {w.is_stale ? "STALE" : (w.last_successful_update?.slice(11, 19) ?? "N/A")}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section
          aria-label="Consolidated Operational Briefing"
          className="xl:col-span-6 bg-[#111622] border border-[#232A3B] rounded overflow-hidden flex flex-col"
        >
          <div className="px-3 py-2.5 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileText className="w-4 h-4 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Consolidated Operational Briefing
              </h2>
            </div>
            <span className="inline-flex items-center gap-1 text-[10px] font-mono text-[#94A3B8]">
              <Cpu className="w-3 h-3" aria-hidden="true" />
              <span>
                {briefing.source}
                {briefing.model_name ? ` (${briefing.model_name})` : ""}
              </span>
            </span>
          </div>
          <div className="p-3.5 space-y-2.5 text-xs">
            <h3 className="text-sm font-semibold text-[#E2E8F0]">{briefing.headline}</h3>
            <p className="text-[#94A3B8] leading-relaxed">{briefing.situation_summary}</p>
            <div className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 text-[#E2E8F0]">
              <span className="font-mono text-[10px] uppercase text-[#EA580C] block mb-1">
                Trade-offs Analysis
              </span>
              {briefing.tradeoffs_summary}
            </div>
            <div>
              <div className="font-mono text-[10px] uppercase text-[#94A3B8] mb-1">
                Recommended Human Actions
              </div>
              <ul className="list-disc list-inside space-y-1 text-[#E2E8F0]">
                {briefing.recommended_actions.map((act, idx) => (
                  <li key={idx}>{act}</li>
                ))}
              </ul>
            </div>
            <div className="text-[10px] font-mono text-[#FBBF24] border-t border-[#232A3B] pt-2">
              {briefing.prototype_notice}
            </div>
          </div>
        </section>
      </div>

      {/* Execution Trace History + Audit Trail */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <section
          aria-label="Orchestration Run Trace History"
          className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
        >
          <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center gap-2">
            <History className="w-3.5 h-3.5 text-[#38BDF8]" aria-hidden="true" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
              Orchestrator Execution History ({run_history.length})
            </h2>
          </div>
          <div className="p-2 space-y-1.5 max-h-56 overflow-y-auto text-xs">
            {run_history.map((r) => (
              <div
                key={r.run_id}
                className="bg-[#0F131C] border border-[#232A3B] rounded p-2 flex items-start justify-between gap-2"
              >
                <div>
                  <div className="font-mono text-[11px] text-[#E2E8F0]">
                    {r.run_id} &bull; {r.scenario_id} ({r.triggered_by})
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">{r.summary}</div>
                </div>
                <div className="text-right shrink-0 space-y-1">
                  <StatusBadge value={r.status} />
                  <div className="font-mono text-[10px] text-[#64748B]">
                    {r.duration_ms.toFixed(1)} ms
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section
          aria-label="Operational Audit Log"
          className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden flex flex-col"
        >
          <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <History className="w-3.5 h-3.5 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Persisted Audit Trail ({effectiveTotal})
              </h2>
            </div>
            {effectiveTotal > AUDIT_PAGE_SIZE && (
              <div className="flex items-center gap-1.5 text-[10px] font-mono">
                <button
                  type="button"
                  disabled={auditOffset === 0}
                  onClick={() => setAuditOffset((o) => Math.max(0, o - AUDIT_PAGE_SIZE))}
                  className="p-0.5 rounded bg-[#0F131C] border border-[#232A3B] disabled:opacity-40"
                  aria-label="Previous audit page"
                >
                  <ChevronLeft className="w-3 h-3" aria-hidden="true" />
                </button>
                <span className="text-[#94A3B8]">
                  {auditOffset + 1}–{Math.min(auditOffset + AUDIT_PAGE_SIZE, effectiveTotal)}
                </span>
                <button
                  type="button"
                  disabled={auditOffset + AUDIT_PAGE_SIZE >= effectiveTotal}
                  onClick={() => setAuditOffset((o) => o + AUDIT_PAGE_SIZE)}
                  className="p-0.5 rounded bg-[#0F131C] border border-[#232A3B] disabled:opacity-40"
                  aria-label="Next audit page"
                >
                  <ChevronRight className="w-3 h-3" aria-hidden="true" />
                </button>
              </div>
            )}
          </div>
          <div className="p-2 space-y-1.5 max-h-56 overflow-y-auto text-xs flex-1">
            {displayedAudit.map((aud) => (
              <div
                key={aud.id}
                className="bg-[#0F131C] border border-[#232A3B] rounded px-2.5 py-1.5 flex items-start justify-between gap-2"
              >
                <div>
                  <div className="font-mono text-[11px] text-[#EA580C]">
                    {aud.action} <span className="text-[#64748B]">({aud.entity_id})</span>
                  </div>
                  <div className="text-[11px] text-[#E2E8F0]">{aud.detail}</div>
                </div>
                <span className="font-mono text-[10px] text-[#64748B] shrink-0">
                  {aud.timestamp.slice(11, 19)}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Honest Google Cloud Services Integration Matrix */}
      {gcpStatus && (
        <section
          aria-label="Google Cloud Services Integration Status"
          className="bg-[#111622] border border-[#232A3B] rounded overflow-hidden"
        >
          <div className="px-3 py-2 bg-[#161C2A] border-b border-[#232A3B] flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Cloud className="w-3.5 h-3.5 text-[#38BDF8]" aria-hidden="true" />
              <h2 className="text-xs font-mono font-semibold uppercase tracking-wide">
                Google Cloud Services Integration Status ({gcpStatus.persistence_backend})
              </h2>
            </div>
            <span className="text-[10px] font-mono text-[#94A3B8]">
              GCP Project:{" "}
              {gcpStatus.project_id_configured ? "Configured" : "Not configured (Local Fallback)"}
            </span>
          </div>
          <div className="p-3 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-2.5 text-xs">
            {gcpStatus.services.map((svc) => (
              <div
                key={svc.service}
                className="bg-[#0F131C] border border-[#232A3B] rounded p-2.5 space-y-1"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-semibold text-[#E2E8F0] text-[11px]">{svc.service}</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#161C2A] text-[#38BDF8]">
                    {svc.status}
                  </span>
                </div>
                <div className="text-[10px] font-mono text-[#EA580C]">{svc.mode}</div>
                <div className="text-[11px] text-[#94A3B8] leading-snug">{svc.details}</div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
