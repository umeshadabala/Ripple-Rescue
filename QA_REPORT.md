# QA_REPORT.md — Ripple-Rescue Verification & Quality Assurance

**Date**: 2026-12-10
**Scope**: Backend agents, orchestrator, deterministic optimiser, FastAPI endpoints, React/Vite frontend build & unit tests, live Open-Meteo & OSRM integration checks, and single-container deployment readiness.

---

## 1. Automated Test Results

### Backend (`pytest`)
Command: `.venv/bin/pytest -v backend/tests`
Result: **15 passed, 0 failed** (1.27s)

| Test | Status | Coverage |
|---|---|---|
| `test_demand_agent_calculations_and_weights` | PASSED | Priority scoring, deficit calculation, configurable weights |
| `test_empty_demand_handled_gracefully` | PASSED | Zero communities handled without crash |
| `test_weather_api_failure_uses_deterministic_fallback` | PASSED | Open-Meteo outage -> labelled `deterministic-fallback` |
| `test_route_api_failure_uses_local_fallback_and_avoids_hazard` | PASSED | OSRM outage -> local bypass detour around `HZ-01` |
| `test_zero_inventory_produces_zero_allocations_without_negative_stock` | PASSED | Zero stock -> 0 proposals, no negative stock |
| `test_insufficient_stock_and_capacity_constraints_never_violated` | PASSED | Stock cap, `payload_weight_kg <= capacity_kg`, medical priority |
| `test_duplicate_vehicle_allocation_impossible_and_breakdown_respected` | PASSED | Vehicle breakdowns excluded; single-wave assignment invariant |
| `test_baseline_vs_optimised_comparison_and_orchestrator_end_to_end` | PASSED | Full 10-stage orchestrator + baseline comparison |
| `test_inventory_agent_detects_negative_stock` | PASSED | Negative stock invariant raises `ValueError` |
| `test_fleet_agent_reports_unavailable_and_duplicate_warnings` | PASSED | Breakdown & duplicate assignment detection |
| `test_hazard_intersection_math` | PASSED | Segment-to-hazard circle intersection geometry |
| `test_health_and_read_endpoints` | PASSED | `/api/health`, `/api/dashboard`, all 7 read endpoints, no leaked secrets |
| `test_delivery_approval_status_transitions_and_stock_consistency` | PASSED | Atomic `available -> reserved -> dispatched -> delivered`, HTTP 409 on duplicate approval & skip transitions |
| `test_scenario_mutations_validation_and_reset` | PASSED | HTTP 422 on invalid coordinates, breakdown/closure toggles, reset |
| `test_rate_limiter_and_gemini_fallback_safety` | PASSED | Invalid `GEMINI_API_KEY` graceful fallback, HTTP 404 on missing API path, HTTP 429 rate limit |

### Frontend (`tsc`, `vite build`, `vitest`)
- `npm --prefix frontend run build`: **PASSED** (`tsc -b && vite build`, built `dist/index.html`, CSS 34.38 kB, JS 385.50 kB in 683 ms).
- `npm --prefix frontend test`: **PASSED** (`1 passed` in `src/App.test.tsx`: dashboard render, map/textual toggle, approval POST call, screen navigation).

---

## 2. Live Integration & Production Serving Checks

- **FastAPI SPA + API Serving Check**: Verified in-process against built `frontend/dist`:
  - `GET /api/health` -> `200 OK` (`gemini_configured: false`, `persistence_mode: in-memory-ephemeral-demo`)
  - `GET /` -> `200 OK` (serves built `index.html`)
  - `GET /api/missing` -> `404 Not Found` (API path isolated from SPA fallback)
  - `GET /api/dashboard` -> `200 OK` (`deliveries: 4, agents: 6`)
- **Live Open-Meteo API Check**: Verified live response for `16.5194, 80.5948`:
  - `source="open-meteo-live"`, `is_live=True`, `temperature_c=30.1`, `precipitation_mm=0.0`, `risk_level=LOW`
- **Live OSRM Public Demo API Check**: Verified live route `WH-01 -> COMM-01` (`lon,lat` order):
  - `source="osrm-public-demo"`, `distance_km=26.24`, `duration_minutes=31.6`, `590` GeoJSON geometry points.
- **Google Stitch MCP**: Verified connection (`projects/5697592571627982396`, design system `assets/15264610425903559560`, 3 generated desktop screens documented in `DESIGN.md`).

---

## 3. Environment Constraints & Unverified Steps

1. **Chrome DevTools Browser Inspection**: `browser` subagent reported Chrome remote debugging was not active (`DevToolsActivePort` ENOENT), so automated live Chromium visual inspection could not be run in this environment. Frontend rendering and interactions were verified via Vitest + React Testing Library + Vite production build + FastAPI static serving tests.
2. **Docker Build & Cloud Run Deployment**: `docker build` was attempted but the host Docker/Colima daemon is not running (`dial unix /Users/umimac/.colima/default/docker.sock: connect: no such file or directory`), and `gcloud` CLI is not installed in this environment. `Dockerfile` and exact deployment commands are prepared and unverified against a live daemon.

---

## 4. Security & Hygiene Verification

- `.env` is excluded via `.gitignore`; `.env.example` contains placeholder keys only.
- No API keys or credentials are hardcoded or returned in `/api/health` or dashboard payloads.
- Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`) and restricted CORS (`GET`, `POST`) configured in `backend/app/main.py`.
- Sliding-window rate limiter (`30 req / 60s`) protects expensive simulation endpoints.
