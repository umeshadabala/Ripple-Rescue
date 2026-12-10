"""Agent 6: Dispatch Coordination converting validated plans into approvable proposals."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import DeliveryProposal, OptimisationComparison


class DispatchCoordinationAgent:
    agent_id = "AGT-06"
    agent_name = "Dispatch Coordination"
    stage_code = "STG-09"
    responsibility = (
        "Package validated allocations, fleet assignments, and safe routes into structured "
        "delivery proposals awaiting human authorisation."
    )

    async def run(
        self,
        proposals: List[DeliveryProposal],
        comparison: OptimisationComparison,
        opt_warnings: List[str],
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[DeliveryProposal]]:
        warnings = list(opt_warnings)
        total_weight = round(sum(p.payload_weight_kg for p in proposals), 1)
        avg_eta = (
            round(sum(p.eta_minutes for p in proposals) / len(proposals), 1)
            if proposals
            else 0.0
        )

        explanation = (
            f"Staged {len(proposals)} delivery proposal(s) totalling {total_weight:,.1f} kg "
            f"(avg ETA {avg_eta} min, {comparison.optimised.critical_priority_coverage_pct}% "
            f"critical coverage). Human approval required before dispatch."
        )
        outputs = {
            "proposals_staged": len(proposals),
            "total_payload_kg": total_weight,
            "average_eta_minutes": avg_eta,
            "critical_coverage_pct": comparison.optimised.critical_priority_coverage_pct,
        }
        return outputs, 0.98, "deterministic-dispatch-planner", explanation, warnings, proposals
