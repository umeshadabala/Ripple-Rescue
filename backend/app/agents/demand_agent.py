"""Agent 2: Demand Assessment with transparent priority scoring and deficit calculation."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    CommunityDemandAssessment,
    CommunityIncident,
    DemandWeights,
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


class DemandAssessmentAgent:
    agent_id = "AGT-02"
    agent_name = "Demand Assessment"
    stage_code = "STG-03"
    responsibility = (
        "Compute community water, food, and medical kit requirements and transparent "
        "priority scores using configurable weights for severity, vulnerability, population, and deficit."
    )

    async def run(
        self, communities: List[CommunityIncident], weights: DemandWeights
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[CommunityDemandAssessment]]:
        if not communities:
            return (
                {"communities_assessed": 0, "total_population": 0},
                1.0,
                "deterministic-demand-model",
                "Zero communities in intake; total demand is empty.",
                [],
                [],
            )

        max_pop = max((c.population for c in communities), default=1) or 1
        weight_sum = (
            weights.severity_weight
            + weights.vulnerability_weight
            + weights.population_weight
            + weights.deficit_weight
        )

        assessments: List[CommunityDemandAssessment] = []
        for comm in communities:
            # Transparent per-capita relief demand calibrated to incident severity
            water_per_person = 2.2 + comm.severity_score * 0.9
            food_per_person = 0.75 + comm.severity_score * 0.28
            med_per_person = 0.025 + comm.severity_score * 0.028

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

            # Deficit ratio across the 3 categories (0..1)
            water_def_ratio = net.water_liters / gross.water_liters if gross.water_liters > 0 else 0.0
            food_def_ratio = net.food_packs / gross.food_packs if gross.food_packs > 0 else 0.0
            med_def_ratio = net.medical_kits / gross.medical_kits if gross.medical_kits > 0 else 0.0
            deficit_ratio = (med_def_ratio * 0.45) + (water_def_ratio * 0.35) + (food_def_ratio * 0.20)
            pop_norm = comm.population / max_pop if max_pop > 0 else 0.0

            raw_score = (
                weights.severity_weight * comm.severity_score
                + weights.vulnerability_weight * comm.vulnerability_index
                + weights.population_weight * pop_norm
                + weights.deficit_weight * deficit_ratio
            ) / weight_sum
            priority_score = round(min(100.0, max(0.0, raw_score * 100.0)), 1)
            tier = _priority_tier(priority_score)

            explanation = (
                f"Score {priority_score}/100 ({tier.value}): "
                f"severity {comm.severity_score:.2f} (w={weights.severity_weight:.2f}), "
                f"vulnerability {comm.vulnerability_index:.2f} (w={weights.vulnerability_weight:.2f}), "
                f"pop {comm.population:,} [norm {pop_norm:.2f}, w={weights.population_weight:.2f}], "
                f"weighted deficit ratio {deficit_ratio:.2f} (w={weights.deficit_weight:.2f})."
            )

            assessments.append(
                CommunityDemandAssessment(
                    community_id=comm.id,
                    community_name=comm.name,
                    population=comm.population,
                    severity_score=comm.severity_score,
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
            f"Ranked {len(assessments)} communities. Top priority: {top.community_name} "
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
        return outputs, 0.96, "deterministic-demand-model", summary_expl, [], assessments
