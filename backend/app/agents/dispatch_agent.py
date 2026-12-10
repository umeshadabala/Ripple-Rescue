"""Agent 8: Dispatch Coordination packaging validated plans into approvable delivery proposals."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import DeliveryProposal, OptimisationComparison


class DispatchCoordinationAgent:
    agent_id = "AGT-08"
    agent_name = "Dispatch Coordination"
    stage_code = "STG-08"
    responsibility = (
        "Deconflict proposal IDs with active dispatches and package validated allocations "
        "into human-approvable delivery proposals with milestone audit trails."
    )

    async def run(
        self,
        new_proposals: List[DeliveryProposal],
        existing_proposals: List[DeliveryProposal],
        comparison: OptimisationComparison,
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[str], List[DeliveryProposal]]:
        existing_ids = {p.id for p in existing_proposals}
        next_num = 1
        staged: List[DeliveryProposal] = []
        for prop in new_proposals:
            while f"PROP-{next_num:03d}" in existing_ids:
                next_num += 1
            prop.id = f"PROP-{next_num:03d}"
            existing_ids.add(prop.id)
            next_num += 1
            staged.append(prop)

        total_weight = round(sum(p.payload_weight_kg for p in staged), 1)
        avg_eta = round(sum(p.eta_minutes for p in staged) / len(staged), 1) if staged else 0.0
        explanation = (
            f"Staged {len(staged)} new delivery proposal(s) totalling {total_weight:,.1f} kg "
            f"(avg ETA {avg_eta} min; {len(existing_proposals)} preserved active/completed delivery records)."
        )
        outputs = {
            "new_proposals_staged": len(staged),
            "preserved_deliveries": len(existing_proposals),
            "total_payload_kg": total_weight,
            "average_eta_minutes": avg_eta,
            "critical_coverage_pct": comparison.optimised.critical_priority_coverage_pct,
        }
        return (
            outputs,
            0.98,
            "deterministic-dispatch-planner",
            explanation,
            [],
            ["optimiser-output", "delivery-ledger"],
            existing_proposals + staged,
        )
