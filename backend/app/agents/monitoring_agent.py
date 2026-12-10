"""Agent 9: Monitoring and Verification auditing hard invariants and generating operational briefing."""

from typing import Any, Dict, List, Tuple

from backend.app.core.config import Settings
from backend.app.models.domain import (
    AffectedCommunity,
    CommunityDemandAssessment,
    DeliveryProposal,
    DeliveryStatus,
    OperationalBriefing,
    OptimisationComparison,
    Vehicle,
    VehicleStatus,
    Warehouse,
    WeatherObservation,
)
from backend.app.services.gemini_briefing import generate_operational_briefing


class MonitoringVerificationAgent:
    agent_id = "AGT-09"
    agent_name = "Monitoring & Verification"
    stage_code = "STG-09"
    responsibility = (
        "Verify zero stock overdraw, zero vehicle over-capacity, zero duplicate vehicle assignment, "
        "valid destination IDs, and compile consolidated operational briefing."
    )

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @staticmethod
    def verify_proposals(
        proposals: List[DeliveryProposal],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        communities: List[AffectedCommunity],
    ) -> List[str]:
        wh_map = {w.id: w for w in warehouses}
        veh_map = {v.id: v for v in vehicles}
        comm_ids = {c.id for c in communities}
        used_vehicles = set()
        wh_draw: Dict[str, Dict[str, int]] = {
            w.id: {"water_liters": 0, "food_packs": 0, "medical_kits": 0} for w in warehouses
        }
        violations: List[str] = []

        pending = [p for p in proposals if p.status == DeliveryStatus.PENDING_APPROVAL]
        for p in pending:
            if p.destination_community_id not in comm_ids:
                violations.append(f"Invalid destination community {p.destination_community_id}")
            if p.vehicle_id in used_vehicles:
                violations.append(f"Duplicate vehicle assignment: {p.vehicle_id}")
            used_vehicles.add(p.vehicle_id)

            veh = veh_map.get(p.vehicle_id)
            if veh is None or veh.status != VehicleStatus.AVAILABLE:
                violations.append(f"Unavailable vehicle assigned: {p.vehicle_id}")
            elif p.payload_weight_kg > veh.capacity_kg + 1e-6:
                violations.append(
                    f"Vehicle {p.vehicle_id} over capacity ({p.payload_weight_kg} > {veh.capacity_kg})"
                )

            if p.intersects_hazard:
                violations.append(f"Proposal {p.id} intersects active road closure")

            wh = wh_map.get(p.source_warehouse_id)
            if wh is None:
                violations.append(f"Unknown warehouse {p.source_warehouse_id}")
            else:
                for field in ("water_liters", "food_packs", "medical_kits"):
                    wh_draw[wh.id][field] += getattr(p.supplies, field)
                    if wh_draw[wh.id][field] > getattr(wh.available_stock, field):
                        violations.append(
                            f"Stock overdraw at {wh.id}.{field}: "
                            f"{wh_draw[wh.id][field]} > {getattr(wh.available_stock, field)}"
                        )
        return violations

    async def run(
        self,
        proposals: List[DeliveryProposal],
        warehouses: List[Warehouse],
        vehicles: List[Vehicle],
        communities: List[AffectedCommunity],
        assessments: List[CommunityDemandAssessment],
        comparison: OptimisationComparison,
        weather: List[WeatherObservation],
    ) -> Tuple[
        Dict[str, Any],
        float,
        str,
        str,
        List[str],
        List[str],
        Tuple[bool, List[DeliveryProposal], OperationalBriefing],
    ]:
        violations = self.verify_proposals(proposals, warehouses, vehicles, communities)
        verified = len(violations) == 0
        final_proposals = (
            proposals
            if verified
            else [p for p in proposals if p.status != DeliveryStatus.PENDING_APPROVAL]
        )

        briefing, briefing_warn = await generate_operational_briefing(
            self.settings,
            assessments,
            [p for p in final_proposals if p.status == DeliveryStatus.PENDING_APPROVAL],
            comparison,
            weather,
        )

        warnings = list(violations)
        if briefing_warn:
            warnings.append(briefing_warn)

        explanation = (
            f"Verification passed for {len(final_proposals)} delivery record(s) (0 stock overdraws, "
            f"0 capacity overloads, 0 duplicate assignments). Briefing generated via {briefing.source}."
            if verified
            else f"Verification rejected staged plan due to invariant violations: {'; '.join(violations)}"
        )
        outputs = {
            "verification_passed": verified,
            "violations_count": len(violations),
            "briefing_source": briefing.source,
            "total_deliveries_verified": len(final_proposals),
        }
        return (
            outputs,
            1.0 if verified else 0.0,
            briefing.source,
            explanation,
            warnings,
            ["dispatch-proposals", "warehouse-ledger", "fleet-registry", briefing.source],
            (verified, final_proposals, briefing),
        )
