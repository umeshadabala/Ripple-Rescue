"""Agent 7: Resource Optimisation running deterministic constrained allocation & baseline comparison."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import (
    CommunityDemandAssessment,
    DeliveryProposal,
    OptimisationComparison,
    RouteAssessment,
    Vehicle,
    Warehouse,
)
from backend.app.services.optimiser import run_optimisation_and_comparison


class ResourceOptimisationAgent:
    agent_id = "AGT-07"
    agent_name = "Resource Optimisation"
    stage_code = "STG-07"
    responsibility = (
        "Execute deterministic constrained resource allocation across competing incidents and "
        "compare against a nearest-warehouse baseline using calculated metrics."
    )

    async def run(
        self,
        assessments: List[CommunityDemandAssessment],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        routes: List[RouteAssessment],
    ) -> Tuple[
        Dict[str, Any],
        float,
        str,
        str,
        List[str],
        List[str],
        Tuple[List[DeliveryProposal], OptimisationComparison],
    ]:
        proposals, comparison, warnings = run_optimisation_and_comparison(
            assessments, warehouses, vehicles, routes
        )
        explanation = (
            f"Generated {len(proposals)} constrained allocation(s): "
            f"{comparison.optimised.critical_priority_coverage_pct}% critical coverage vs "
            f"{comparison.baseline.critical_priority_coverage_pct}% baseline "
            f"({comparison.optimised.medical_fulfilled_pct}% medical kits, "
            f"{comparison.optimised.total_distance_km} km total route)."
        )
        outputs = {
            "proposals_computed": len(proposals),
            "optimised_critical_coverage_pct": comparison.optimised.critical_priority_coverage_pct,
            "baseline_critical_coverage_pct": comparison.baseline.critical_priority_coverage_pct,
            "optimised_distance_km": comparison.optimised.total_distance_km,
            "baseline_distance_km": comparison.baseline.total_distance_km,
        }
        return (
            outputs,
            0.98,
            "deterministic-constrained-optimiser",
            explanation,
            warnings,
            ["demand-assessments", "warehouse-ledger", "fleet-registry", "route-assessments"],
            (proposals, comparison),
        )
