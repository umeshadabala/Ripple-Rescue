# QA_REPORT.md — Ripple-Rescue Quality & Verification Report

**Date**: 2026-12-10
**Scope**: Complete 7-dimension PromptWars upgrade — Google Cloud SDK adapters (`backend/app/gcp/`), Firestore rules & indexes, Firebase Auth RBAC, concurrent multi-agent execution & scoped MCP server, frontend bundle splitting & a11y audit, and expanded 56-test verification suite.

---

## 1. Automated Quality Gates Executed

Unified command executed: `./scripts/quality.sh`

| Gate | Command | Result | Details |
|---|---|---|---|
| Backend Lint | `.venv/bin/ruff check backend` | **PASSED** | 0 errors, 0 warnings across 55 Python files |
| Backend Format | `.venv/bin/ruff format --check backend` | **PASSED** | 55 files formatted cleanly |
| Backend Typecheck | `.venv/bin/mypy backend` | **PASSED** | `Success: no issues found in 55 source files` (`disallow_untyped_defs = true`, `pydantic.mypy`) |
| Backend Tests & Coverage | `.venv/bin/pytest -v --cov=backend/app --cov-report=term-missing backend/tests` | **PASSED** | **44 passed, 0 failed** in 92.43s; **92% total coverage** (3434 stmts, 262 missed) |
| Frontend Lint | `npm --prefix frontend run lint` (`eslint .`) | **PASSED** | 0 errors, 0 warnings (TypeScript, React Hooks, `jsx-a11y`) |
| Frontend Format | `npm --prefix frontend run format:check` | **PASSED** | All matched files pass Prettier formatting |
| Frontend Typecheck | `npm --prefix frontend run typecheck` (`tsc -b --noEmit`) | **PASSED** | 0 TypeScript errors |
| Frontend Tests + A11y | `npm --prefix frontend run test` (`vitest run`) | **PASSED** | **12 passed, 0 failed** across `App.test.tsx` (6) & `Accessibility.test.tsx` (`axe-core` across all 6 screens, 6) in 840 ms |
| Frontend Production Build | `npm --prefix frontend run build` (`vite build`) | **PASSED** | Code-split build (`index` 20.22 kB, `react-vendor` 142.94 kB, `leaflet` 155.29 kB, lazy routes 8.28–19.68 kB) in 703 ms |
| Secret Scan | `git grep` secret pattern check | **PASSED** | 0 secrets detected in tracked files |

---

## 2. Live FastAPI + Built SPA Verification

Verified serving built `frontend/dist` and `/api/*` via FastAPI `TestClient`:
- `GET /`: **HTTP 200** (`4.13 ms`)
- `GET /api/health`: **HTTP 200** (`1.21 ms`)
- `GET /api/dashboard`: **HTTP 200** (`5309.33 ms` cold initial 9-agent pipeline inside offline sandbox)
- `GET /api/gcp/status`: **HTTP 200** (`1.19 ms`)
- `GET /api/audit-logs?limit=5&offset=0`: **HTTP 200** (`1.04 ms`)
- `GET /api/mcp/tools`: **HTTP 200** (`0.93 ms`)
- `POST /api/translate`: **HTTP 200** (`2.13 ms`)

---

## 3. Issues Found & Fixed During Upgrade

1. **Incident Document Schema Alignment**: Aligned `IncidentDocumentRecord` across frontend `LiveIncidentsScreen.tsx` / `types/api.ts` and backend `storage_service.py` on `document_id`, `object_path`, and `storage_backend="google-cloud-storage" | "local-private-vault"`.
2. **Defensive Frontend Fetch Handling**: Added `Array.isArray(res?.documents)` and `Array.isArray(res?.services)` checks in `LiveIncidentsScreen.tsx` and `AgentNetworkScreen.tsx` so isolated mocked responses never crash state transitions.
3. **Upload Validation HTTP Status & MIME Accept**: Enforced `415 Unsupported Media Type` cleanly in `DocumentStorageService.validate_upload` and added both extensions and MIME types to `<input type="file" accept="...">`.
4. **Atomic Firestore Reservation Placement**: Scoped `FirestoreRepository.atomic_reserve_delivery(...)` exclusively inside `SimulationStateStore.approve_delivery`, preventing unintended calls in rejection/transition paths.
5. **Lazy Screen Testing & Bundle Chunking**: Updated `frontend/vite.config.ts` `manualChunks(id)` to eliminate the empty `react-vendor` chunk warning, and awaited lazy `<Suspense>` routes cleanly in `App.test.tsx`.
6. **Pub/Sub Event Payload Validation**: Enforced required `timestamp` on `PubSubEventPayload` so invalid webhooks cleanly route to DLQ tracking.

---

## 4. Environment Constraints & Checks Not Executed

1. **Docker Build & Local Container Run**: Host Colima daemon is stopped/restricted in sandbox; `Dockerfile` could not be built locally.
2. **Live Google Cloud Execution**: `gcloud`, `firebase` CLI, and Application Default Credentials (`ADC`) were absent on the host (`ENV_KEYS: []`), so live Cloud Run deployment and live credentialed GCP API calls remain unexecuted.
3. **`pip-audit` Vulnerability DB Lookup**: `.venv/bin/pip-audit` requires network access to PyPI JSON API and failed to query advisories inside the offline sandbox.
4. **Playwright E2E**: `playwright` binary is not installed; E2E API + WebSocket + persistence + RBAC workflows are covered via FastAPI `TestClient` and Vitest UI/accessibility tests.
