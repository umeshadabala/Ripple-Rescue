"""Optional Google GenAI SDK operational briefing generator with deterministic fallback."""

import asyncio
import json
from datetime import datetime, timezone
from typing import List, Optional

from backend.app.core.config import Settings
from backend.app.models.domain import (
    CommunityDemandAssessment,
    DeliveryProposal,
    OperationalBriefing,
    OptimisationComparison,
    WeatherObservation,
)


def build_deterministic_briefing(
    assessments: List[CommunityDemandAssessment],
    proposals: List[DeliveryProposal],
    comparison: OptimisationComparison,
    weather: List[WeatherObservation],
) -> OperationalBriefing:
    """Create a deterministic structured operational briefing without an LLM."""
    now_iso = datetime.now(timezone.utc).isoformat()
    top_comm = (
        max(assessments, key=lambda a: a.priority_score) if assessments else None
    )
    total_pop = sum(a.population for a in assessments)
    high_risk_weather = [
        w for w in weather if w.risk_level.value in {"CRITICAL", "HIGH"}
    ]

    headline = (
        f"Vijayawada-Krishna Flood Response: {len(proposals)} proposals staged across "
        f"{len(assessments)} communities ({total_pop:,} residents)"
    )
    if top_comm:
        situation = (
            f"Highest urgency sector is {top_comm.community_name} "
            f"(priority {top_comm.priority_score}/100, {top_comm.priority_tier.value}). "
            f"Optimised plan achieves {comparison.optimised.critical_priority_coverage_pct}% critical coverage "
            f"and {comparison.optimised.medical_fulfilled_pct}% medical kit fulfilment across "
            f"{comparison.optimised.total_distance_km} km total route distance."
        )
    else:
        situation = "No active community demand recorded in the current scenario."

    if high_risk_weather:
        situation += (
            f" {len(high_risk_weather)} meteorological zone(s) indicate HIGH/CRITICAL rain or wind conditions "
            "(advisory forecast only)."
        )

    tradeoffs_summary = " ".join(comparison.tradeoffs)

    actions = [
        f"Review and authorise {len(proposals)} pending delivery proposal(s) before physical dispatch.",
        "Verify active road closure boundaries (Prakasham Barrage / NH corridors) with district field teams.",
    ]
    if comparison.optimised.fulfilled_demand_pct < 100.0:
        actions.append(
            f"Current regional inventory meets {comparison.optimised.fulfilled_demand_pct}% of total demand; "
            "request state-level replenishment for remaining water and ration deficits."
        )

    return OperationalBriefing(
        generated_at=now_iso,
        source="deterministic-template",
        model_name=None,
        headline=headline,
        situation_summary=situation,
        tradeoffs_summary=tradeoffs_summary,
        recommended_actions=actions,
    )


async def generate_operational_briefing(
    settings: Settings,
    assessments: List[CommunityDemandAssessment],
    proposals: List[DeliveryProposal],
    comparison: OptimisationComparison,
    weather: List[WeatherObservation],
) -> tuple[OperationalBriefing, Optional[str]]:
    """Optionally summarize structured findings via Google GenAI SDK; never alters allocations."""
    fallback = build_deterministic_briefing(
        assessments, proposals, comparison, weather
    )
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key:
        return fallback, None

    try:
        from google import genai
        from google.genai import types

        structured_context = {
            "communities": [
                {
                    "name": a.community_name,
                    "priority_score": a.priority_score,
                    "tier": a.priority_tier.value,
                    "net_deficit": a.net_deficit.model_dump(),
                }
                for a in assessments
            ],
            "optimisation": comparison.model_dump(),
            "proposals": [
                {
                    "id": p.id,
                    "from": p.source_warehouse_id,
                    "to": p.destination_community_id,
                    "vehicle": p.vehicle_id,
                    "supplies": p.supplies.model_dump(),
                    "distance_km": p.distance_km,
                    "eta_min": p.eta_minutes,
                }
                for p in proposals
            ],
            "weather_summary": [
                {
                    "location": w.location_name,
                    "risk": w.risk_level.value,
                    "precip_mm": w.precipitation_mm,
                    "source": w.source,
                }
                for w in weather
            ],
        }

        prompt = (
            "You are assisting an emergency logistics coordinator. Summarize the following "
            "deterministic optimisation outputs into concise JSON with keys: "
            "'headline' (string), 'situation_summary' (string, max 2 sentences), "
            "'tradeoffs_summary' (string, max 2 sentences), and 'recommended_actions' (list of 3 short strings). "
            "Do NOT invent quantities, distances, or confirm real-world safety.\n\n"
            f"DATA:\n{json.dumps(structured_context)}"
        )

        def _invoke_sync() -> str:
            client = genai.Client(api_key=api_key)
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                    max_output_tokens=400,
                ),
            )
            return resp.text or ""

        raw_text = await asyncio.wait_for(asyncio.to_thread(_invoke_sync), timeout=8.0)
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict) or not parsed.get("headline"):
            raise ValueError("Invalid Gemini JSON payload.")

        actions = parsed.get("recommended_actions")
        if not isinstance(actions, list) or not actions:
            actions = fallback.recommended_actions

        return (
            OperationalBriefing(
                generated_at=datetime.now(timezone.utc).isoformat(),
                source="gemini-genai",
                model_name=settings.gemini_model,
                headline=str(parsed["headline"])[:200],
                situation_summary=str(
                    parsed.get("situation_summary") or fallback.situation_summary
                )[:600],
                tradeoffs_summary=str(
                    parsed.get("tradeoffs_summary") or fallback.tradeoffs_summary
                )[:500],
                recommended_actions=[str(a)[:200] for a in actions[:4]],
            ),
            None,
        )
    except Exception as exc:
        warning = (
            f"Gemini briefing unavailable ({type(exc).__name__}); using deterministic briefing."
        )
        return fallback, warning
