"""Compatibility wrapper delegating operational briefing generation to VertexGeminiClient."""

from typing import List, Optional, Tuple

from backend.app.core.config import Settings
from backend.app.gcp.vertex_gemini import VertexGeminiClient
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
    return VertexGeminiClient.build_deterministic_briefing(
        assessments, proposals, comparison, weather
    )


async def generate_operational_briefing(
    settings: Settings,
    assessments: List[CommunityDemandAssessment],
    proposals: List[DeliveryProposal],
    comparison: OptimisationComparison,
    weather: List[WeatherObservation],
) -> Tuple[OperationalBriefing, Optional[str]]:
    """Summarize structured findings via Vertex AI / Gemini SDK with deterministic fallback."""
    client = VertexGeminiClient(settings)
    return await client.generate_briefing(assessments, proposals, comparison, weather)
