"""Agent 4: Inventory Intelligence for multi-warehouse stock validation and shortage tracking."""

from typing import Any, Dict, List, Tuple

from backend.app.models.domain import CommunityDemandAssessment, SupplyBundle, Warehouse


class InventoryIntelligenceAgent:
    agent_id = "AGT-04"
    agent_name = "Inventory Intelligence"
    stage_code = "STG-04"
    responsibility = (
        "Track available, reserved, and dispatched relief supplies across warehouses; "
        "prevent negative stock and identify supply shortages against net demand."
    )

    async def run(
        self,
        warehouses: List[Warehouse],
        assessments: List[CommunityDemandAssessment],
    ) -> Tuple[Dict[str, Any], float, str, str, List[str], List[str], Dict[str, Any]]:
        warnings: List[str] = []

        for wh in warehouses:
            for field in ("water_liters", "food_packs", "medical_kits"):
                if getattr(wh.available_stock, field) < 0:
                    raise ValueError(f"Negative stock invariant violated at {wh.id}.{field}")

        agg_avail = SupplyBundle(
            water_liters=sum(w.available_stock.water_liters for w in warehouses),
            food_packs=sum(w.available_stock.food_packs for w in warehouses),
            medical_kits=sum(w.available_stock.medical_kits for w in warehouses),
        )
        agg_res = SupplyBundle(
            water_liters=sum(w.reserved_stock.water_liters for w in warehouses),
            food_packs=sum(w.reserved_stock.food_packs for w in warehouses),
            medical_kits=sum(w.reserved_stock.medical_kits for w in warehouses),
        )
        agg_disp = SupplyBundle(
            water_liters=sum(w.dispatched_stock.water_liters for w in warehouses),
            food_packs=sum(w.dispatched_stock.food_packs for w in warehouses),
            medical_kits=sum(w.dispatched_stock.medical_kits for w in warehouses),
        )

        req_water = sum(a.net_deficit.water_liters for a in assessments)
        req_food = sum(a.net_deficit.food_packs for a in assessments)
        req_med = sum(a.net_deficit.medical_kits for a in assessments)

        shortage = SupplyBundle(
            water_liters=max(0, req_water - agg_avail.water_liters),
            food_packs=max(0, req_food - agg_avail.food_packs),
            medical_kits=max(0, req_med - agg_avail.medical_kits),
        )

        if agg_avail.is_empty():
            warnings.append("Total warehouse available inventory is zero; no cargo can be staged.")
        elif not shortage.is_empty():
            warnings.append(
                f"Supply deficit exceeds available stock by {shortage.water_liters:,} L water, "
                f"{shortage.food_packs:,} food packs, {shortage.medical_kits:,} medical kits."
            )

        explanation = (
            f"Verified {len(warehouses)} depot(s). Available stock: {agg_avail.water_liters:,} L water, "
            f"{agg_avail.food_packs:,} food packs, {agg_avail.medical_kits:,} medical kits "
            f"(reserved: {agg_res.total_units():,}, dispatched: {agg_disp.total_units():,})."
        )
        outputs = {
            "warehouse_count": len(warehouses),
            "available_stock": agg_avail.model_dump(),
            "reserved_stock": agg_res.model_dump(),
            "dispatched_stock": agg_disp.model_dump(),
            "projected_shortage": shortage.model_dump(),
        }
        payload = {
            "available": agg_avail,
            "reserved": agg_res,
            "dispatched": agg_disp,
            "shortage": shortage,
        }
        return (
            outputs,
            1.0,
            "deterministic-inventory-ledger",
            explanation,
            warnings,
            ["warehouse-ledger"],
            payload,
        )
