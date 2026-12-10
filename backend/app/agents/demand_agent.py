"""Agent 3: Demand Forecasting calculating community supply needs and priority scores."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    AffectedCommunity,
    CommunityDemandAssessment,
    DemandWeights,
    IncidentExposureAssessment,
    SeverityTier,
    SupplyBundle,
)


def _priority_tier(score: float) -> SeverityTier:
    if score >= 75.0:
        return SeverityTier.CRITICAL
    if score >= 55.0:
        return SeverityTier.HIGH
    if score >= 35.0:
        return SeverityTier.MODERATE
    return SeverityTier.LOW


class DemandForecastingAgent:
    agent_id = "AGT-03"
    agent_name = "Demand Forecasting"
    stage_code = "STG-03"
    responsibility = (
        "Forecast community drinking water, food ration, and medical kit requirements and compute "
        "transparent priority rankings across competing incidents using configurable weights."
    )

    async def run(
        self,
        communities: List[AffectedCommunity],
        incident_assessments: List[IncidentExposureAssessment],
        weights: DemandWeights,
    ) -> Tuple[
        Dict[str, Any],
        float,
        str,
        str,
        List[str],
        List[str],
        List[CommunityDemandAssessment],
    ]:
        if not communities:
            return (
                {"communities_assessed": 0, "total_population": 0},
                1.0,
                "deterministic-demand-model",
                "Zero communities in intake; total demand is empty.",
                [],
                ["community-registry"],
                [],
            )

        inc_map = {a.incident_id: a for a in incident_assessments}
        max_pop = max((c.population for c in communities), default=1) or 1
        weight_sum = (
            weights.severity_weight
            + weights.vulnerability_weight
            + weights.population_weight
            + weights.deficit_weight
        )

        assessments: List[CommunityDemandAssessment] = []
        for comm in communities:
            inc_assess = inc_map.get(comm.incident_id)
            effective_sev = (
                max(comm.severity_score, inc_assess.adjusted_severity)
                if inc_assess
                else comm.severity_score
            )
            water_per_person = 2.2 + effective_sev * 0.9
            food_per_person = 0.75 + effective_sev * 0.28
            med_per_person = 0.025 + effective_sev * 0.028

            gross = SupplyBundle(
                water_liters=int(round(comm.population * water_per_person)),
                food_packs=int(round(comm.population * food_per_person)),
                medical_kits=int(round(comm.population * med_per_person)),
            )
            net = SupplyBundle(
                water_liters=max(0, gross.water_liters - comm.available_supplies.water_liters),
                food_packs=max(0, gross.food_packs - comm.available_supplies.food_packs),
                medical_kits=max(0, gross.medical_kits - comm.available_supplies.medical_kits),
            )

            water_def_ratio = (
                net.water_liters / gross.water_liters if gross.water_liters > 0 else 0.0
            )
            food_def_ratio = net.food_packs / gross.food_packs if gross.food_packs > 0 else 0.0
            med_def_ratio = net.medical_kits / gross.medical_kits if gross.medical_kits > 0 else 0.0
            deficit_ratio = (
                (med_def_ratio * 0.45) + (water_def_ratio * 0.35) + (food_def_ratio * 0.20)
            )
            pop_norm = comm.population / max_pop if max_pop > 0 else 0.0

            raw_score = (
                weights.severity_weight * effective_sev
                + weights.vulnerability_weight * comm.vulnerability_index
                + weights.population_weight * pop_norm
                + weights.deficit_weight * deficit_ratio
            ) / weight_sum
            priority_score = round(min(100.0, max(0.0, raw_score * 100.0)), 1)
            tier = _priority_tier(priority_score)

            explanation = (
                f"Score {priority_score}/100 ({tier.value}): "
                f"effective severity {effective_sev:.2f} (w={weights.severity_weight:.2f}), "
                f"vulnerability {comm.vulnerability_index:.2f} (w={weights.vulnerability_weight:.2f}), "
                f"pop {comm.population:,} [norm {pop_norm:.2f}, w={weights.population_weight:.2f}], "
                f"deficit ratio {deficit_ratio:.2f} (w={weights.deficit_weight:.2f})."
            )

            assessments.append(
                CommunityDemandAssessment(
                    community_id=comm.id,
                    incident_id=comm.incident_id,
                    community_name=comm.name,
                    population=comm.population,
                    severity_score=effective_sev,
                    vulnerability_index=comm.vulnerability_index,
                    priority_score=priority_score,
                    priority_tier=tier,
                    gross_requirement=gross,
                    available_supplies=comm.available_supplies,
                    net_deficit=net,
                    priority_explanation=explanation,
                )
            )

        assessments.sort(key=lambda a: a.priority_score, reverse=True)
        total_water = sum(a.net_deficit.water_liters for a in assessments)
        total_food = sum(a.net_deficit.food_packs for a in assessments)
        total_med = sum(a.net_deficit.medical_kits for a in assessments)
        top = assessments[0]

        summary_expl = (
            f"Forecasted {len(assessments)} communities. Top priority: {top.community_name} "
            f"({top.priority_score}/100, {top.priority_tier.value}). "
            f"Aggregate net deficit: {total_water:,} L water, {total_food:,} food packs, {total_med:,} medical kits."
        )
        outputs = {
            "communities_assessed": len(assessments),
            "top_priority_community": top.community_id,
            "top_priority_score": top.priority_score,
            "total_net_deficit": {
                "water_liters": total_water,
                "food_packs": total_food,
                "medical_kits": total_med,
            },
        }
        return (
            outputs,
            0.96,
            "deterministic-demand-model",
            summary_expl,
            [],
            ["community-registry", "emergency-assessments"],
            assessments,
        )
