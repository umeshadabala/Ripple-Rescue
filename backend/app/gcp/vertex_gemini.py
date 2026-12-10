"""Vertex AI & Gemini structured reasoning layer with strict schema validation and fallback."""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Literal, Optional, Tuple

if TYPE_CHECKING:
    from google import genai

from pydantic import BaseModel, Field

from backend.app.core.config import Settings
from backend.app.gcp.cloud_logging import log_structured
from backend.app.models.domain import (
    CommunityDemandAssessment,
    DeliveryProposal,
    OperationalBriefing,
    OptimisationComparison,
    WeatherObservation,
)

logger = logging.getLogger("ripple_rescue.vertex_gemini")


class StructuredBriefingPayload(BaseModel):
    headline: str = Field(..., min_length=4, max_length=200)
    situation_summary: str = Field(..., min_length=10, max_length=700)
    tradeoffs_summary: str = Field(..., min_length=5, max_length=600)
    recommended_actions: List[str] = Field(..., min_length=1, max_length=5)


class StructuredMultilingualNotice(BaseModel):
    english_message: str = Field(..., min_length=5, max_length=600)
    safety_note: str = Field(..., min_length=5, max_length=250)


class VertexGeminiClient:
    """Reasoning client supporting Vertex AI (`vertexai=True`) or Gemini API key with bounded retries."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def mode(self) -> Literal["vertex-ai", "gemini-api-key", "deterministic-disabled"]:
        if self.settings.vertex_ai_enabled and (self.settings.gcp_project_id or "").strip():
            return "vertex-ai"
        if (self.settings.gemini_api_key or "").strip():
            return "gemini-api-key"
        return "deterministic-disabled"

    def _build_client(self) -> "genai.Client":
        from google import genai

        if self.mode == "vertex-ai":
            return genai.Client(
                vertexai=True,
                project=self.settings.gcp_project_id,
                location=self.settings.gcp_location,
            )
        return genai.Client(api_key=self.settings.gemini_api_key)

    async def _generate_json_with_retry(self, prompt: str, max_tokens: int = 450) -> str:
        from google.genai import types

        def _invoke() -> str:
            client = self._build_client()
            resp = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                    max_output_tokens=max_tokens,
                ),
            )
            return str(resp.text or "")

        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                return await asyncio.wait_for(asyncio.to_thread(_invoke), timeout=8.0)
            except Exception as exc:
                last_exc = exc
                log_structured(
                    logger,
                    logging.WARNING,
                    "Gemini/Vertex AI generation attempt failed",
                    attempt=attempt + 1,
                    error=type(exc).__name__,
                )
        raise RuntimeError(f"Gemini failed after retries: {type(last_exc).__name__}")

    @staticmethod
    def build_deterministic_briefing(
        assessments: List[CommunityDemandAssessment],
        proposals: List[DeliveryProposal],
        comparison: OptimisationComparison,
        weather: List[WeatherObservation],
    ) -> OperationalBriefing:
        now_iso = datetime.now(timezone.utc).isoformat()
        top_comm = max(assessments, key=lambda a: a.priority_score) if assessments else None
        total_pop = sum(a.population for a in assessments)
        high_wx = [w for w in weather if w.risk_level.value in {"CRITICAL", "HIGH"}]

        headline = (
            f"Multi-Incident Relief Response: {len(proposals)} proposals staged across "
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

        if high_wx:
            situation += f" {len(high_wx)} meteorological zone(s) indicate HIGH/CRITICAL conditions (advisory forecast only)."

        actions = [
            f"Review and authorise or reject {len(proposals)} pending delivery proposal(s) before dispatch.",
            "Verify active road closure boundaries and weather conditions with local field teams.",
        ]
        if comparison.optimised.fulfilled_demand_pct < 100.0:
            actions.append(
                f"Warehouse inventory covers {comparison.optimised.fulfilled_demand_pct}% of demand; request replenishment for remaining deficits."
            )

        return OperationalBriefing(
            generated_at=now_iso,
            source="deterministic-template",
            model_name=None,
            headline=headline,
            situation_summary=situation,
            tradeoffs_summary=" ".join(comparison.tradeoffs),
            recommended_actions=actions,
        )

    async def generate_briefing(
        self,
        assessments: List[CommunityDemandAssessment],
        proposals: List[DeliveryProposal],
        comparison: OptimisationComparison,
        weather: List[WeatherObservation],
    ) -> Tuple[OperationalBriefing, Optional[str]]:
        fallback = self.build_deterministic_briefing(assessments, proposals, comparison, weather)
        if self.mode == "deterministic-disabled":
            return fallback, None

        context = {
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
            "You are assisting an emergency logistics coordinator. Summarize the deterministic "
            "results below into JSON matching keys: headline, situation_summary, tradeoffs_summary, "
            "recommended_actions (list of strings). Never invent stock, coordinates, or safety guarantees.\n\n"
            f"DATA:\n{json.dumps(context)}"
        )

        try:
            raw = await self._generate_json_with_retry(prompt)
            validated = StructuredBriefingPayload.model_validate_json(raw)
            source_label: Literal["gemini-genai"] = "gemini-genai"
            return (
                OperationalBriefing(
                    generated_at=datetime.now(timezone.utc).isoformat(),
                    source=source_label,
                    model_name=f"{self.settings.gemini_model} ({self.mode})",
                    headline=validated.headline,
                    situation_summary=validated.situation_summary,
                    tradeoffs_summary=validated.tradeoffs_summary,
                    recommended_actions=validated.recommended_actions,
                ),
                None,
            )
        except Exception as exc:
            warn = f"Vertex/Gemini briefing unavailable ({type(exc).__name__}); using deterministic briefing."
            return fallback, warn

    async def draft_relief_instruction(
        self,
        community_name: str,
        supplies_summary: str,
        eta_minutes: float,
    ) -> Tuple[StructuredMultilingualNotice, str]:
        """Draft a validated English relief notification from deterministic delivery numbers."""
        deterministic = StructuredMultilingualNotice(
            english_message=(
                f"Relief Notice for {community_name}: Dispatch staged with {supplies_summary}. "
                f"Estimated arrival in {eta_minutes:.0f} minutes via verified safe corridor."
            ),
            safety_note="Confirm local road passability and shelter reception before offloading.",
        )
        if self.mode == "deterministic-disabled":
            return deterministic, "deterministic-template"

        prompt = (
            "Draft a concise operational relief notification JSON with keys 'english_message' and "
            "'safety_note' preserving these exact facts without inventing numbers:\n"
            f"Community: {community_name}\nSupplies: {supplies_summary}\nETA: {eta_minutes:.0f} minutes."
        )
        try:
            raw = await self._generate_json_with_retry(prompt, max_tokens=220)
            validated = StructuredMultilingualNotice.model_validate_json(raw)
            return validated, self.mode
        except Exception:
            return deterministic, "deterministic-fallback"
