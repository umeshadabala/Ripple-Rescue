# Testing & Quality Assurance — Ripple-Rescue

Ripple-Rescue uses a single reproducible quality gate script (`./scripts/quality.sh`) backed by `ruff`, `mypy`, `pytest` + `pytest-cov`, `eslint`, `prettier`, `tsc`, `vitest`, and `axe-core`. Full latest observed execution logs and defect fixes are recorded in [QA_REPORT.md](../QA_REPORT.md).

---

## 1. Unified Quality Pipeline (`./scripts/quality.sh`)

```bash
./scripts/quality.sh
```

What `./scripts/quality.sh` executes sequentially:
1. `.venv/bin/ruff check backend` (errors + Bandit `S` security lint)
2. `.venv/bin/ruff format --check backend`
3. `.venv/bin/mypy backend` (`disallow_untyped_defs = true`, `pydantic.mypy`)
4. `.venv/bin/pytest -v --cov=backend/app --cov-report=term-missing backend/tests`
5. `npm --prefix frontend run quality` (`eslint .`, `prettier --check`, `tsc -b --noEmit`, `vitest run`, `tsc -b && vite build`)
6. `git grep` secret pattern check across tracked files

---

## 2. Automated Test Suites

### Backend Suites (`backend/tests/` — 44 Tests, 92% Coverage across 3,434 Statements)

| Suite File | Focus Areas Covered |
|---|---|
| `test_agents_and_optimiser.py` | Open-Meteo cache & cold failure fallback; CompositeGeocoding fallback & cache; NASA EONET outage; OSRM routing (`lon,lat`) & bypass fallback; 9-agent orchestrator + retries; zero-stock & partial fulfilment; DB schema migrations |
| `test_api_integration.py` | `/api/health` and all read endpoints; scenario switching (`vijayawada-flood`, `himachal-cyclone`, `manila-typhoon`); custom incident/community/warehouse/vehicle creation; full delivery lifecycle (`PENDING_APPROVAL` -> `APPROVED` -> `DISPATCHED` -> `IN_TRANSIT` -> `DELIVERED` & `FAILED`); double-booking lock prevention; `/api/ws` real-time stream; scenario mutation + rate limiting |
| `test_gcp_services.py` | Vertex AI / Gemini mode selection, schema validation & timeout fallback; Cloud Translation EN/TE/HI token protection & API failure fallback; Cloud Storage MIME (`415`), size (`413`), traversal & local/GCS roundtrip; Pub/Sub push dedup, auth & DLQ; Cloud Logging redaction & `ContextVar` correlation; `FirestoreRepository` save/load, pagination & `@transactional` double-approval prevention; GCP API endpoints |
| `test_security_and_mcp.py` | `AUTH_REQUIRED` `401` enforcement; Firebase JWT mock verification & expiry rejection; backend RBAC (`403`) across 4 roles; security headers, `X-Request-ID`, `413` body limit; scoped MCP permissions; concurrent approval `asyncio.gather` conflict (`409`); agent timeout isolation & orchestrator `idempotency_key`; `/api/audit-logs` pagination |
| `test_domain_and_optimisation_invariants.py` | Competing multi-incident prioritization & stock cap; zero available vehicles -> 0 proposals; cargo weight cap within `capacity_kg`; invalid coordinate `ValidationError`; invalid state transition `409`; incident update demand recalculation; `_select_repository` fallback; MCP corridor & translation tools |

### Frontend & Accessibility Suites (`frontend/src/` — 12 Tests)

| Suite File | Focus Areas Covered |
|---|---|
| `App.test.tsx` (6 tests) | Command Centre render, KPIs, map layers & textual summary toggle; WebSocket `agent.progress` banner & duplicate `event_id` deduplication; scenario switching; delivery approval; global city search; lazy route navigation across all 6 screens; API error retry; `X-Dev-Role` RBAC header switching; Vertex notice draft + Telugu translation flow; multipart incident document upload & download link; delivery table pagination |
| `Accessibility.test.tsx` (6 tests) | Automated `axe-core` audit (with jsdom `color-contrast` rule disabled due to jsdom CSS limitation) verifying zero ARIA, label, landmark, or table structure violations across all 6 rendered screens |
