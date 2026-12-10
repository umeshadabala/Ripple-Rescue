"""Deterministic constrained resource allocation optimiser and nearest-warehouse baseline."""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from backend.app.models.domain import (
    SUPPLY_UNIT_WEIGHT_KG,
    CommunityDemandAssessment,
    DeliveryProposal,
    DeliveryStatus,
    OptimisationComparison,
    RouteAssessment,
    SeverityTier,
    StrategyMetrics,
    SupplyBundle,
    SupplyCategory,
    Vehicle,
    VehicleStatus,
    Warehouse,
)


@dataclass
class AllocationPlanItem:
    warehouse_id: str
    warehouse_name: str
    community_id: str
    community_name: str
    vehicle_id: str
    vehicle_callsign: str
    supplies: SupplyBundle
    payload_weight_kg: float
    priority_score: float
    priority_tier: SeverityTier
    route: RouteAssessment
    rationale: str


def _pack_cargo_by_priority(
    deficit: Dict[str, int],
    stock: Dict[str, int],
    capacity_kg: float,
    category_order: List[SupplyCategory],
    proportional: bool = False,
) -> SupplyBundle:
    """Pack supplies into a vehicle without ever exceeding stock, deficit, or capacity_kg."""
    if capacity_kg <= 0:
        return SupplyBundle()

    alloc = {
        SupplyCategory.WATER_LITERS.value: 0,
        SupplyCategory.FOOD_PACKS.value: 0,
        SupplyCategory.MEDICAL_KITS.value: 0,
    }
    remaining_kg = capacity_kg

    if proportional:
        # Baseline naive packing: split vehicle weight budget across categories proportionally to remaining deficit weight
        needed_weights = {
            cat.value: min(deficit[cat.value], stock[cat.value]) * SUPPLY_UNIT_WEIGHT_KG[cat]
            for cat in category_order
        }
        total_needed_kg = sum(needed_weights.values())
        if total_needed_kg <= 0:
            return SupplyBundle()
        for cat in category_order:
            unit_w = SUPPLY_UNIT_WEIGHT_KG[cat]
            share_kg = remaining_kg * (needed_weights[cat.value] / total_needed_kg)
            max_by_share = int(share_kg // unit_w)
            qty = min(deficit[cat.value], stock[cat.value], max_by_share)
            if qty > 0:
                alloc[cat.value] += qty
        # Fill any leftover kg in order
        used_kg = sum(
            alloc[c.value] * SUPPLY_UNIT_WEIGHT_KG[c] for c in category_order
        )
        leftover_kg = max(0.0, capacity_kg - used_kg)
        for cat in category_order:
            unit_w = SUPPLY_UNIT_WEIGHT_KG[cat]
            can_fit = int(leftover_kg // unit_w)
            avail = min(deficit[cat.value] - alloc[cat.value], stock[cat.value] - alloc[cat.value])
            add_qty = min(can_fit, max(0, avail))
            if add_qty > 0:
                alloc[cat.value] += add_qty
                leftover_kg -= add_qty * unit_w
        return SupplyBundle(**alloc)

    # Optimised priority-ordered packing: Medical Kits -> Drinking Water -> Food Packs
    for cat in category_order:
        unit_w = SUPPLY_UNIT_WEIGHT_KG[cat]
        max_by_weight = int(remaining_kg // unit_w)
        qty = min(deficit[cat.value], stock[cat.value], max_by_weight)
        if qty > 0:
            alloc[cat.value] = qty
            remaining_kg = round(remaining_kg - qty * unit_w, 4)

    return SupplyBundle(**alloc)


def _compute_metrics(
    strategy_name: str,
    plans: List[AllocationPlanItem],
    assessments: List[CommunityDemandAssessment],
    warehouses: List[Warehouse],
    vehicles: List[Vehicle],
) -> StrategyMetrics:
    """Calculate actual observed metrics from allocation plans with zero hardcoded values."""
    total_dist = round(sum(p.route.distance_km for p in plans), 2)

    req_water = sum(a.net_deficit.water_liters for a in assessments)
    req_food = sum(a.net_deficit.food_packs for a in assessments)
    req_med = sum(a.net_deficit.medical_kits for a in assessments)

    alloc_water = sum(p.supplies.water_liters for p in plans)
    alloc_food = sum(p.supplies.food_packs for p in plans)
    alloc_med = sum(p.supplies.medical_kits for p in plans)

    # Weight-normalized total demand fulfilment percentage
    req_total_kg = (
        req_water * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.WATER_LITERS]
        + req_food * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.FOOD_PACKS]
        + req_med * SUPPLY_UNIT_WEIGHT_KG[SupplyCategory.MEDICAL_KITS]
    )
    alloc_total_kg = sum(p.payload_weight_kg for p in plans)

    fulfilled_pct = round((alloc_total_kg / req_total_kg * 100.0), 1) if req_total_kg > 0 else 100.0
    water_pct = round((alloc_water / req_water * 100.0), 1) if req_water > 0 else 100.0
    food_pct = round((alloc_food / req_food * 100.0), 1) if req_food > 0 else 100.0
    med_pct = round((alloc_med / req_med * 100.0), 1) if req_med > 0 else 100.0

    # Critical priority coverage: priority-weighted fulfilment across medical (3x), water (2x), food (1.2x)
    # weighted by each community's priority_score
    weighted_req = 0.0
    weighted_alloc = 0.0
    alloc_by_comm: Dict[str, Dict[str, int]] = {}
    for p in plans:
        bucket = alloc_by_comm.setdefault(
            p.community_id, {"water_liters": 0, "food_packs": 0, "medical_kits": 0}
        )
        bucket["water_liters"] += p.supplies.water_liters
        bucket["food_packs"] += p.supplies.food_packs
        bucket["medical_kits"] += p.supplies.medical_kits

    for a in assessments:
        w = max(0.1, a.priority_score / 100.0)
        got = alloc_by_comm.get(a.community_id, {"water_liters": 0, "food_packs": 0, "medical_kits": 0})
        weighted_req += w * (
            a.net_deficit.medical_kits * 30.0
            + a.net_deficit.water_liters * 2.0
            + a.net_deficit.food_packs * 1.2
        )
        weighted_alloc += w * (
            min(a.net_deficit.medical_kits, got["medical_kits"]) * 30.0
            + min(a.net_deficit.water_liters, got["water_liters"]) * 2.0
            + min(a.net_deficit.food_packs, got["food_packs"]) * 1.2
        )

    critical_cov_pct = (
        round((weighted_alloc / weighted_req * 100.0), 1) if weighted_req > 0 else 100.0
    )

    avail_fleet_kg = sum(
        v.capacity_kg for v in vehicles if v.status == VehicleStatus.AVAILABLE
    )
    utilisation_pct = (
        round(min(100.0, (alloc_total_kg / avail_fleet_kg * 100.0)), 1)
        if avail_fleet_kg > 0
        else 0.0
    )

    return StrategyMetrics(
        strategy_name=strategy_name,
        total_distance_km=total_dist,
        fulfilled_demand_pct=fulfilled_pct,
        critical_priority_coverage_pct=critical_cov_pct,
        resource_utilisation_pct=utilisation_pct,
        deliveries_count=len(plans),
        total_units_allocated=alloc_water + alloc_food + alloc_med,
        water_fulfilled_pct=water_pct,
        food_fulfilled_pct=food_pct,
        medical_fulfilled_pct=med_pct,
    )


def _run_nearest_warehouse_baseline(
    assessments: List[CommunityDemandAssessment],
    warehouses: List[Warehouse],
    vehicles: List[Vehicle],
    route_lookup: Dict[Tuple[str, str], RouteAssessment],
) -> List[AllocationPlanItem]:
    """Baseline: intake-order communities matched strictly to nearest feasible warehouse."""
    stock_map = {
        w.id: {
            "water_liters": w.available_stock.water_liters,
            "food_packs": w.available_stock.food_packs,
            "medical_kits": w.available_stock.medical_kits,
        }
        for w in warehouses
    }
    wh_map = {w.id: w for w in warehouses}
    avail_vehicles = [v for v in vehicles if v.status == VehicleStatus.AVAILABLE]
    used_vehicle_ids = set()
    plans: List[AllocationPlanItem] = []

    # Intake order (no priority sorting)
    for comm in assessments:
        deficit = {
            "water_liters": comm.net_deficit.water_liters,
            "food_packs": comm.net_deficit.food_packs,
            "medical_kits": comm.net_deficit.medical_kits,
        }
        if sum(deficit.values()) <= 0:
            continue

        # Sort warehouses strictly by shortest route distance
        candidate_whs = sorted(
            warehouses,
            key=lambda w: route_lookup[(w.id, comm.community_id)].distance_km
            if (w.id, comm.community_id) in route_lookup
            else 9999.0,
        )

        for wh in candidate_whs:
            if sum(deficit.values()) <= 0:
                break
            route = route_lookup.get((wh.id, comm.community_id))
            if route is None or route.intersects_hazard:
                continue

            wh_stock = stock_map[wh.id]
            if sum(wh_stock.values()) <= 0:
                continue

            # Pick first available vehicle at this warehouse
            for veh in avail_vehicles:
                if veh.id in used_vehicle_ids or veh.home_warehouse_id != wh.id:
                    continue
                bundle = _pack_cargo_by_priority(
                    deficit=deficit,
                    stock=wh_stock,
                    capacity_kg=veh.capacity_kg,
                    category_order=[
                        SupplyCategory.FOOD_PACKS,
                        SupplyCategory.WATER_LITERS,
                        SupplyCategory.MEDICAL_KITS,
                    ],
                    proportional=True,
                )
                if bundle.is_empty():
                    continue
                used_vehicle_ids.add(veh.id)
                for cat in ["water_liters", "food_packs", "medical_kits"]:
                    qty = getattr(bundle, cat)
                    deficit[cat] -= qty
                    wh_stock[cat] -= qty
                plans.append(
                    AllocationPlanItem(
                        warehouse_id=wh.id,
                        warehouse_name=wh_map[wh.id].name,
                        community_id=comm.community_id,
                        community_name=comm.community_name,
                        vehicle_id=veh.id,
                        vehicle_callsign=veh.callsign,
                        supplies=bundle,
                        payload_weight_kg=bundle.total_weight_kg(),
                        priority_score=comm.priority_score,
                        priority_tier=comm.priority_tier,
                        route=route,
                        rationale="Nearest-warehouse baseline (proportional cargo, intake order).",
                    )
                )
                if sum(deficit.values()) <= 0:
                    break

    return plans


def _run_optimised_allocation(
    assessments: List[CommunityDemandAssessment],
    warehouses: List[Warehouse],
    vehicles: List[Vehicle],
    route_lookup: Dict[Tuple[str, str], RouteAssessment],
) -> List[AllocationPlanItem]:
    """Priority-aware, hazard-avoiding, capacity-constrained deterministic optimiser."""
    stock_map = {
        w.id: {
            "water_liters": w.available_stock.water_liters,
            "food_packs": w.available_stock.food_packs,
            "medical_kits": w.available_stock.medical_kits,
        }
        for w in warehouses
    }
    wh_map = {w.id: w for w in warehouses}
    avail_vehicles = [v for v in vehicles if v.status == VehicleStatus.AVAILABLE]
    used_vehicle_ids = set()

    # Track remaining deficits by community
    remaining_deficits: Dict[str, Dict[str, int]] = {
        a.community_id: {
            "water_liters": a.net_deficit.water_liters,
            "food_packs": a.net_deficit.food_packs,
            "medical_kits": a.net_deficit.medical_kits,
        }
        for a in assessments
    }

    sorted_comms = sorted(assessments, key=lambda a: a.priority_score, reverse=True)
    plans: List[AllocationPlanItem] = []

    # Pass 1: Assign at least one optimal dispatch to every community in descending priority order
    # Pass 2: Assign remaining available vehicles to remaining highest-priority deficits
    for pass_num in (1, 2):
        for comm in sorted_comms:
            deficit = remaining_deficits[comm.community_id]
            if sum(deficit.values()) <= 0:
                continue

            if pass_num == 1 and any(p.community_id == comm.community_id for p in plans):
                continue

            # Score all feasible (warehouse, vehicle) pairs
            best_score = -1e9
            best_choice = None

            for veh in avail_vehicles:
                if veh.id in used_vehicle_ids:
                    continue
                wh_id = veh.home_warehouse_id
                wh = wh_map.get(wh_id)
                route = route_lookup.get((wh_id, comm.community_id))
                if wh is None or route is None or route.intersects_hazard:
                    continue

                wh_stock = stock_map[wh_id]
                if sum(wh_stock.values()) <= 0:
                    continue

                candidate_bundle = _pack_cargo_by_priority(
                    deficit=deficit,
                    stock=wh_stock,
                    capacity_kg=veh.capacity_kg,
                    category_order=[
                        SupplyCategory.MEDICAL_KITS,
                        SupplyCategory.WATER_LITERS,
                        SupplyCategory.FOOD_PACKS,
                    ],
                    proportional=False,
                )
                if candidate_bundle.is_empty():
                    continue

                # Objective function:
                # + Maximize priority-weighted critical cargo (medical + water + food)
                # + Bonus for clean un-detoured route
                # - Distance penalty
                # - Over-sized truck penalty when deficit is small
                cargo_utility = (
                    candidate_bundle.medical_kits * 45.0
                    + candidate_bundle.water_liters * 2.2
                    + candidate_bundle.food_packs * 1.4
                )
                detour_penalty = 800.0 if route.detour_applied else 0.0
                distance_penalty = route.distance_km * 120.0
                capacity_waste_penalty = max(
                    0.0, veh.capacity_kg - candidate_bundle.total_weight_kg()
                ) * 0.35

                score = cargo_utility - detour_penalty - distance_penalty - capacity_waste_penalty
                if score > best_score:
                    best_score = score
                    best_choice = (wh, veh, route, candidate_bundle)

            if best_choice is None:
                continue

            wh, veh, route, bundle = best_choice
            used_vehicle_ids.add(veh.id)
            for cat in ["water_liters", "food_packs", "medical_kits"]:
                qty = getattr(bundle, cat)
                deficit[cat] -= qty
                stock_map[wh.id][cat] -= qty

            rationale = (
                f"Priority {comm.priority_tier.value} ({comm.priority_score}/100): "
                f"assigned {veh.id} ({veh.capacity_kg:.0f} kg cap) from {wh.id} via {route.source} "
                f"({route.distance_km} km, {route.duration_minutes} min). "
                "Packed Medical Kits -> Drinking Water -> Food Packs."
            )
            if route.detour_applied:
                rationale += " Bypassed active road closure using advisory corridor."

            plans.append(
                AllocationPlanItem(
                    warehouse_id=wh.id,
                    warehouse_name=wh.name,
                    community_id=comm.community_id,
                    community_name=comm.community_name,
                    vehicle_id=veh.id,
                    vehicle_callsign=veh.callsign,
                    supplies=bundle,
                    payload_weight_kg=bundle.total_weight_kg(),
                    priority_score=comm.priority_score,
                    priority_tier=comm.priority_tier,
                    route=route,
                    rationale=rationale,
                )
            )

    return plans


def run_optimisation_and_comparison(
    assessments: List[CommunityDemandAssessment],
    warehouses: List[Warehouse],
    vehicles: List[Vehicle],
    routes: List[RouteAssessment],
) -> Tuple[List[DeliveryProposal], OptimisationComparison, List[str]]:
    """Run deterministic constrained optimisation and compare against nearest-warehouse baseline."""
    route_lookup: Dict[Tuple[str, str], RouteAssessment] = {
        (r.origin_id, r.destination_id): r for r in routes
    }

    baseline_plans = _run_nearest_warehouse_baseline(
        assessments, warehouses, vehicles, route_lookup
    )
    optimised_plans = _run_optimised_allocation(
        assessments, warehouses, vehicles, route_lookup
    )

    baseline_metrics = _compute_metrics(
        "Nearest-Warehouse Baseline", baseline_plans, assessments, warehouses, vehicles
    )
    optimised_metrics = _compute_metrics(
        "Constrained Priority Optimiser", optimised_plans, assessments, warehouses, vehicles
    )

    proposals: List[DeliveryProposal] = []
    for idx, plan in enumerate(optimised_plans, start=1):
        proposals.append(
            DeliveryProposal(
                id=f"PROP-{idx:03d}",
                source_warehouse_id=plan.warehouse_id,
                source_warehouse_name=plan.warehouse_name,
                destination_community_id=plan.community_id,
                destination_community_name=plan.community_name,
                vehicle_id=plan.vehicle_id,
                vehicle_callsign=plan.vehicle_callsign,
                supplies=plan.supplies,
                payload_weight_kg=plan.payload_weight_kg,
                priority_score=plan.priority_score,
                priority_tier=plan.priority_tier,
                distance_km=plan.route.distance_km,
                eta_minutes=plan.route.duration_minutes,
                route_id=plan.route.route_id,
                route_source=plan.route.source,
                route_confidence=plan.route.confidence,
                intersects_hazard=plan.route.intersects_hazard,
                status=DeliveryStatus.PENDING_APPROVAL,
                rationale=plan.rationale,
            )
        )

    tradeoffs: List[str] = []
    if optimised_metrics.critical_priority_coverage_pct >= baseline_metrics.critical_priority_coverage_pct:
        tradeoffs.append(
            f"Critical priority coverage changed by {round(optimised_metrics.critical_priority_coverage_pct - baseline_metrics.critical_priority_coverage_pct, 1):+.1f} percentage points by prioritizing medical kits and drinking water for highest-severity communities."
        )
    if optimised_metrics.medical_fulfilled_pct != baseline_metrics.medical_fulfilled_pct:
        tradeoffs.append(
            f"Medical kit fulfilment reached {optimised_metrics.medical_fulfilled_pct}% vs {baseline_metrics.medical_fulfilled_pct}% in baseline by loading medical kits before bulk rations."
        )
    detour_count = sum(1 for p in optimised_plans if p.route.detour_applied)
    if detour_count > 0:
        tradeoffs.append(
            f"{detour_count} corridor(s) bypassed active simulated road closures via longer detour routes, trading distance for corridor passability."
        )
    if not tradeoffs:
        tradeoffs.append(
            "All feasible available vehicles and non-blocked corridors were utilized within strict warehouse stock and payload bounds."
        )

    assumptions = [
        "Unit payload weights: 1 L water = 1.0 kg, 1 food pack = 1.2 kg, 1 medical kit = 3.0 kg.",
        "Each available vehicle executes at most one active dispatch wave per allocation cycle (no overlapping assignments).",
        "Stock reservations are strictly bounded by current warehouse available inventory (zero negative stock).",
        "Routes intersecting active simulated road closures are excluded unless a non-intersecting bypass route exists.",
    ]

    comparison = OptimisationComparison(
        baseline=baseline_metrics,
        optimised=optimised_metrics,
        distance_delta_km=round(
            optimised_metrics.total_distance_km - baseline_metrics.total_distance_km, 2
        ),
        fulfilled_demand_delta_pct=round(
            optimised_metrics.fulfilled_demand_pct - baseline_metrics.fulfilled_demand_pct, 1
        ),
        critical_coverage_delta_pct=round(
            optimised_metrics.critical_priority_coverage_pct
            - baseline_metrics.critical_priority_coverage_pct,
            1,
        ),
        utilisation_delta_pct=round(
            optimised_metrics.resource_utilisation_pct
            - baseline_metrics.resource_utilisation_pct,
            1,
        ),
        tradeoffs=tradeoffs,
        assumptions=assumptions,
    )

    warnings: List[str] = []
    if len(proposals) == 0 and any(not a.net_deficit.is_empty() for a in assessments):
        warnings.append(
            "Zero feasible delivery proposals could be generated under current stock, fleet, and road-closure constraints."
        )

    return proposals, comparison, warnings
