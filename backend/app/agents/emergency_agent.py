"""Agent 2: Emergency Assessment evaluating incident severity, weather exposure, and hazard proximity."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    EmergencyIncident,
    HazardZone,
    IncidentExposureAssessment,
    IncidentLifecycleStatus,
    SeverityTier,
    WeatherObservation,
)
from backend.app.providers.routing_provider import haversine_km


def _tier_from_score(score: float) -> SeverityTier:
    if score >= 0.80:
        return SeverityTier.CRITICAL
    if score >= 0.60:
        return SeverityTier.HIGH
    if score >= 0.40:
        return SeverityTier.MODERATE
    return SeverityTier.LOW


class EmergencyAssessmentAgent:
    agent_id = "AGT-02"
    agent_name = "Emergency Assessment"
    stage_code = "STG-02"
    responsibility = (
        "Assess active emergency incidents by combining reported severity, coordinate-specific "
        "weather risk, and nearby active hazard closures into an operational escalation tier."
    )

    async def run(
        self,
        incidents: List[EmergencyIncident],
        weather: List[WeatherObservation],
        hazards: List[HazardZone],
    ) -> Tuple[
        Dict[str, Any],
        float,
        str,
        str,
        List[str],
        List[str],
        List[IncidentExposureAssessment],
    ]:
        active_incidents = [
            inc for inc in incidents if inc.status != IncidentLifecycleStatus.RESOLVED
        ]
        if not active_incidents:
            return (
                {"active_incidents": 0},
                1.0,
                "deterministic-incident-assessor",
                "Zero active incidents require emergency assessment.",
                [],
                ["incident-registry"],
                [],
            )

        wx_by_inc: Dict[str, WeatherObservation] = {
            w.incident_id: w for w in weather if w.incident_id
        }
        mult_map = {
            SeverityTier.LOW: 1.00,
            SeverityTier.MODERATE: 1.05,
            SeverityTier.HIGH: 1.12,
            SeverityTier.CRITICAL: 1.20,
        }

        assessments: List[IncidentExposureAssessment] = []
        for inc in active_incidents:
            wx = wx_by_inc.get(inc.id)
            wx_risk = wx.risk_level if wx else SeverityTier.LOW
            wx_mult = mult_map[wx_risk]

            nearby_hazards = [
                h
                for h in hazards
                if h.active
                and haversine_km(
                    inc.coordinates.lat,
                    inc.coordinates.lon,
                    h.coordinates.lat,
                    h.coordinates.lon,
                )
                <= (h.radius_km + 15.0)
            ]
            hazard_boost = min(0.08, len(nearby_hazards) * 0.03)
            adjusted = round(min(1.0, inc.severity_score * wx_mult + hazard_boost), 3)
            tier = _tier_from_score(adjusted)

            rationale = (
                f"Base severity {inc.severity_score:.2f} x weather multiplier {wx_mult:.2f} "
                f"({wx_risk.value}) + {hazard_boost:.2f} for {len(nearby_hazards)} nearby active hazard(s) "
                f"=> adjusted severity {adjusted:.2f} ({tier.value})."
            )
            assessments.append(
                IncidentExposureAssessment(
                    incident_id=inc.id,
                    incident_title=inc.title,
                    location_name=inc.location_name,
                    base_severity=inc.severity_score,
                    weather_risk=wx_risk,
                    weather_risk_multiplier=wx_mult,
                    nearby_hazard_count=len(nearby_hazards),
                    adjusted_severity=adjusted,
                    escalation_tier=tier,
                    rationale=rationale,
                )
            )

        assessments.sort(key=lambda a: a.adjusted_severity, reverse=True)
        top = assessments[0]
        explanation = (
            f"Evaluated {len(assessments)} active incident(s). Peak escalation: {top.incident_title} "
            f"({top.escalation_tier.value}, adjusted severity {top.adjusted_severity:.2f})."
        )
        outputs = {
            "active_incidents": len(assessments),
            "critical_incidents": sum(
                1 for a in assessments if a.escalation_tier == SeverityTier.CRITICAL
            ),
            "top_incident_id": top.incident_id,
            "top_adjusted_severity": top.adjusted_severity,
        }
        return (
            outputs,
            0.95,
            "deterministic-incident-assessor",
            explanation,
            [],
            ["incident-registry", "weather-observations", "hazard-zones"],
            assessments,
        )
