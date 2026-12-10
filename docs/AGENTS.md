# Multi-Agent Architecture — Ripple-Rescue

Ripple-Rescue implements **nine collaborating Python specialist agents** coordinated by `EmergencyOrchestrator` (`backend/app/agents/orchestrator.py`). Safety-critical resource math, inventory bounds, capacity caps, and invariant audits are strictly deterministic; generative AI (`VertexGeminiClient`) is confined to summarizing already-validated structured data.

---

## 1. Orchestration & Concurrency Flow

```mermaid
sequenceDiagram
    participant ORCH as EmergencyOrchestrator
    participant A1 as AGT-01 Weather
    participant A2 as AGT-02 Emergency
    participant A3 as AGT-03 Demand
    participant A4 as AGT-04 Inventory
    participant A5 as AGT-05 Fleet
    participant A6 as AGT-06 Route
    participant A7 as AGT-07 Optimiser
    participant A8 as AGT-08 Dispatch
    participant A9 as AGT-09 Monitor & Verify

    ORCH->>A1: Query Open-Meteo + NASA EONET (max_retries=1)
    A1-->>ORCH: List[WeatherObservation], DisasterFeedStatus
    ORCH->>A2: Assess incidents vs weather & active hazards
    A2-->>ORCH: List[IncidentExposureAssessment]
    ORCH->>A3: Score communities & deficits with DemandWeights
    A3-->>ORCH: List[CommunityDemandAssessment]
    par Concurrent Independent Assessment (asyncio.gather)
        ORCH->>A4: Validate warehouse stock & shortfalls
        ORCH->>A5: Audit vehicle status & capacities
        ORCH->>A6: Evaluate routes & closures (OSRM, max_retries=1)
    end
    A4 & A5 & A6-->>ORCH: Validated ledger, fleet, & route corridors
    ORCH->>A7: Constrained optimisation vs Nearest-Warehouse baseline
    A7-->>ORCH: Candidate proposals & OptimisationComparison
    ORCH->>A8: Deconflict IDs with active/completed deliveries
    A8-->>ORCH: Combined DeliveryProposal list
    ORCH->>A9: Verify invariants & generate OperationalBriefing
    A9-->>ORCH: Verified flag, final proposals, OperationalBriefing
```

---

## 2. Specialist Agent Specifications

| ID | Agent Class | Module | Deterministic vs External | Retry / Timeout | Key Invariants & Failure Handling |
|---|---|---|---|---|---|
| `AGT-01` | `WeatherIntelligenceAgent` | `weather_agent.py` | External APIs (`OpenMeteoWeatherProvider`, `NasaEonetFeedProvider`) | `15.0s` timeout, `max_retries=1` | Concurrent `asyncio.gather` over target coordinates; retains stale TTL cache or labelled fallback on error |
| `AGT-02` | `EmergencyAssessmentAgent` | `emergency_agent.py` | Deterministic math | `15.0s` timeout | Excludes `RESOLVED` incidents; applies weather multipliers (`1.00–1.20`) and hazard proximity boost (`<=0.08`) |
| `AGT-03` | `DemandForecastingAgent` | `demand_agent.py` | Deterministic weighted scoring | `15.0s` timeout | Calculates water (`2.2 + 0.9*sev` L/p), food (`0.75 + 0.28*sev`), and medical kits (`0.025 + 0.028*sev`), subtracting on-hand community stock |
| `AGT-04` | `InventoryIntelligenceAgent` | `inventory_agent.py` | Deterministic validation | `15.0s` timeout (parallel) | Raises error on negative stock; reports aggregate `available`, `reserved`, `dispatched`, and projected shortfall |
| `AGT-05` | `FleetManagementAgent` | `fleet_agent.py` | Deterministic fleet scan | `15.0s` timeout (parallel) | Flags duplicate active assignments and unavailable vehicles (`UNAVAILABLE` breakdown list) |
| `AGT-06` | `RouteIntelligenceAgent` | `route_agent.py` | External API (`OSRMRoutingProvider`) + deterministic geometry check | `15.0s` timeout, `max_retries=1` (parallel) | Enforces `lon,lat` OSRM queries, evaluates corridor intersections against active `HazardZone` circles, computes perpendicular detour waypoints, falls back locally on API failure |
| `AGT-07` | `ResourceOptimisationAgent` | `optimisation_agent.py` | Deterministic constrained heuristic | `15.0s` timeout | Executes `_run_optimised_allocation` and `_run_nearest_warehouse_baseline` via `optimiser.py` |
| `AGT-08` | `DispatchCoordinationAgent` | `dispatch_agent.py` | Deterministic ID sequencing | `15.0s` timeout | Preserves non-`PENDING_APPROVAL` active/completed records and assigns non-colliding `PROP-###` IDs |
| `AGT-09` | `MonitoringVerificationAgent` | `monitoring_agent.py` | Deterministic invariant audit + optional Gemini summary | `15.0s` timeout (`8.0s` LLM timeout, 2 attempts) | Audits zero stock overdraw, zero capacity overload, zero duplicate vehicles, valid destinations, and zero active hazard intersection; strips staged `PENDING_APPROVAL` batch if violated |

---

## 3. Execution Trace, Fault Isolation & Idempotency

Every agent runs inside `execute_agent_step()` (`backend/app/agents/base.py`), which:
1. Binds `agent_execution_id_ctx` (`ContextVar`) for correlated JSON logs.
2. Publishes `agent.progress` WebSocket events (`RUNNING` -> `COMPLETED` | `DEGRADED` | `FAILED`).
3. Measures exact millisecond duration via `time.perf_counter()`.
4. Wraps execution in `asyncio.wait_for(..., timeout=15.0)` and catches exceptions so a timed-out or failing step emits a `FAILED` report instead of crashing FastAPI.
5. `EmergencyOrchestrator.run(...)` binds `incident_id_ctx` and accepts an optional `idempotency_key` cache (`max 32` entries) to prevent redundant concurrent execution on duplicate triggers.
