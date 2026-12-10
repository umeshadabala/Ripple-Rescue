"""Agent 5: Fleet Management for vehicle availability, capacity, and breakdown tracking."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import Vehicle, VehicleStatus


class FleetManagementAgent:
    agent_id = "AGT-05"
    agent_name = "Fleet Management"
    stage_code = "STG-05"
    responsibility = (
        "Track vehicle locations, payload capacities, availability, and active assignments; "
        "prevent overlapping assignments and surface breakdown impacts."
    )

    async def run(
        self, vehicles: List[Vehicle]
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[str], Dict[str, Any]]:
        warnings: List[str] = []
        available = [v for v in vehicles if v.status == VehicleStatus.AVAILABLE]
        assigned = [
            v for v in vehicles if v.status in (VehicleStatus.ASSIGNED, VehicleStatus.EN_ROUTE)
        ]
        unavailable = [v for v in vehicles if v.status == VehicleStatus.UNAVAILABLE]

        seen_deliveries = set()
        for v in assigned:
            if v.assigned_delivery_id:
                if v.assigned_delivery_id in seen_deliveries:
                    warnings.append(
                        f"Duplicate assignment detected for delivery {v.assigned_delivery_id}."
                    )
                seen_deliveries.add(v.assigned_delivery_id)

        if unavailable:
            reasons = "; ".join(
                f"{v.id} ({v.breakdown_reason or 'unavailable'})" for v in unavailable
            )
            warnings.append(f"{len(unavailable)} vehicle(s) unavailable: {reasons}")

        if not available:
            warnings.append("Zero available vehicles ready for new dispatch proposals.")

        total_avail_cap = round(sum(v.capacity_kg for v in available), 1)
        explanation = (
            f"Fleet status across {len(vehicles)} unit(s): {len(available)} available "
            f"({total_avail_cap:,.0f} kg payload capacity), {len(assigned)} assigned/en-route, "
            f"{len(unavailable)} unavailable."
        )
        outputs = {
            "total_vehicles": len(vehicles),
            "available_count": len(available),
            "assigned_count": len(assigned),
            "unavailable_count": len(unavailable),
            "available_capacity_kg": total_avail_cap,
        }
        payload = {
            "available_vehicles": available,
            "available_capacity_kg": total_avail_cap,
        }
        return (
            outputs,
            1.0,
            "deterministic-fleet-registry",
            explanation,
            warnings,
            ["fleet-registry"],
            payload,
        )
