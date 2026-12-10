# Resource Optimisation Methodology — Ripple-Rescue

Ripple-Rescue uses a **deterministic constrained allocation heuristic** implemented in `backend/app/services/optimiser.py` rather than delegating allocation math to generative language models. Every number displayed in the optimisation comparison UI is computed directly from the current run's deliveries and scenario state.

---

## 1. Demand Priority Calculation (`AGT-03`)

For each affected community $c$, `DemandForecastingAgent` computes gross daily requirements using effective severity $s_{\text{eff}} = \max(s_c, s_{\text{inc,adj}}) \in [0.05, 1.0]$:

$$\text{Water}_c = \text{round}\big(\text{Pop}_c \cdot (2.2 + 0.9 \, s_{\text{eff}})\big) \text{ L}$$
$$\text{Food}_c = \text{round}\big(\text{Pop}_c \cdot (0.75 + 0.28 \, s_{\text{eff}})\big) \text{ packs}$$
$$\text{Medical}_c = \text{round}\big(\text{Pop}_c \cdot (0.025 + 0.028 \, s_{\text{eff}})\big) \text{ kits}$$

Net deficit subtracts community supplies already on hand ($\max(0, \text{gross} - \text{available})$). Composite deficit ratio prioritizes medical kits ($0.45$), water ($0.35$), and food ($0.20$), yielding community priority score $\in [0, 100]$:

$$\text{Score}_c = \text{round}\left(100 \cdot \frac{w_s s_{\text{eff}} + w_v v_c + w_p \frac{\text{Pop}_c}{\max \text{Pop}} + w_d d_c}{w_s + w_v + w_p + w_d},\ 1\right)$$

---

## 2. cargo Unit Weights & Hard Invariants

Defined in `backend/app/models/domain.py` (`SUPPLY_UNIT_WEIGHT_KG`):
- Drinking water: `1.0 kg / L`
- Food pack: `2.5 kg / pack`
- Medical kit: `6.0 kg / kit`

Hard invariants enforced during packing (`_pack_cargo_by_priority`) and verified again by `AGT-09` (`verify_proposals`):
1. **Zero Negative Stock & No Over-Allocation**: $\sum_{p \in \text{wh}} q_{p,k} \le \text{available}_{wh,k}$.
2. **Capacity Cap**: $\sum_k q_{p,k} \cdot w_k \le \text{capacity\_kg}_{\text{veh}}$.
3. **Unique Active Vehicle Lock**: Each `AVAILABLE` vehicle may receive at most one `PENDING_APPROVAL` assignment per plan; broken (`UNAVAILABLE`), `ASSIGNED`, or `EN_ROUTE` vehicles are excluded.
4. **Hazard Exclusion**: Routes with `intersects_hazard == True` are strictly rejected (`continue`).

---

## 3. Optimised Allocator vs. Nearest-Warehouse Baseline

### Nearest-Warehouse Baseline (`_run_nearest_warehouse_baseline`)
- Processes communities in raw intake order without priority sorting.
- Selects strictly the shortest-distance feasible warehouse with available stock and vehicles.
- Packs cargo **proportionally** (`Food -> Water -> Medical`) rather than prioritizing life-critical items under weight caps.

### Constrained Priority Optimiser (`_run_optimised_allocation`)
- **Two-pass priority dispatch**: Sorts communities descending by `priority_score`. Pass 1 gives every high-priority community at least one vehicle dispatch before Pass 2 assigns leftover vehicles/stock for secondary trips (supporting multi-incident competition and partial fulfilment).
- **Critical Cargo Packing Order**: Strictly packs `MEDICAL_KITS -> WATER_LITERS -> FOOD_PACKS`.
- **Utility Function** for each feasible `(warehouse, vehicle, route)` triple:

$$U = (45.0 \, q_{\text{med}} + 2.2 \, q_{\text{water}} + 1.4 \, q_{\text{food}}) - 800 \cdot \mathbb{I}_{\text{detour}} - P_{\text{weather}} - 120.0 \, \text{dist}_{\text{km}} - 0.35 \, (\text{cap}_{\text{kg}} - \text{load}_{\text{kg}})$$

Where $P_{\text{weather}} \in \{0, 120, 300\}$ for `LOW/MODERATE`, `HIGH`, and `CRITICAL` route weather risk.

> **Algorithm Honesty**: Because the solver evaluates pairwise feasible `(vehicle, home_warehouse, community)` tuples greedily across sorted priority passes rather than solving a global MILP, runtime scales in linear polynomial time ($O(C \cdot V)$ per pass) without solver dependencies, while guaranteeing all hard feasibility constraints.

---

## 4. Comparison Metrics (`_compute_metrics`)

Both strategies report identical observed metrics:
- `total_distance_km`: Sum of route distances across assigned plans.
- `fulfilled_demand_pct`: Weight-normalized percentage of aggregate community net deficit fulfilled.
- `critical_priority_coverage_pct`: Weighted fulfilment weighted by community $\max(0.1, \text{priority\_score}/100)$ and urgency (`30` medical, `2.0` water, `1.2` food).
- `resource_utilisation_pct`: Ratio of allocated cargo weight to total `AVAILABLE` fleet capacity.
