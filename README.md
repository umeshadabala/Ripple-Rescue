# Ripple-Rescue

> **Every second matters. Every resource counts.**

Ripple-Rescue is a real-time, multi-location emergency response and relief supply-chain coordination platform. It coordinates disaster intelligence, multi-region incidents, affected communities, warehouse inventories, response fleets, road-closure-aware routing, multilingual relief advisories, and human-authorised delivery planning across **nine specialist Python agents**, a **deterministic constrained optimiser**, **Firestore / SQLAlchemy persistence**, **Firebase Auth RBAC**, **scoped MCP tooling**, and a **WebSocket + Cloud Pub/Sub event pipeline**.

---

## 1. Architecture

```mermaid
flowchart LR
    WS["WebSocket /api/ws + Pub/Sub"] --- ORCH["EmergencyOrchestrator (9 Agents)"]
    ORCH --> A1["AGT-01: Weather Intelligence (Open-Meteo + EONET)"]
    A1 --> A2["AGT-02: Emergency Assessment"]
    A2 --> A3["AGT-03: Demand Forecasting"]
    A3 --> A4["AGT-04: Inventory Intelligence"]
    A3 --> A5["AGT-05: Fleet Management"]
    A3 --> A6["AGT-06: Route Intelligence (OSRM + Closures)"]
    A4 & A5 & A6 --> A7["AGT-07: Resource Optimisation + Baseline"]
    A7 --> A8["AGT-08: Dispatch Coordination"]
    A8 --> A9["AGT-09: Monitoring & Verification + Vertex/Gemini Briefing"]
    A9 --> DB["Firestore / SQLite / PostgreSQL"]
```

Independent post-demand stages (`AGT-04`, `AGT-05`, `AGT-06`) execute concurrently via `asyncio.gather` under per-agent `asyncio.wait_for` timeouts, pipeline `idempotency_key` support, and correlated `request_id` / `incident_id` / `agent_execution_id` structured JSON logging.

---

## 2. Google Cloud Integrations & Security

See [GOOGLE_SERVICES.md](file:///Users/umimac/Documents/Ripple_Rescue/GOOGLE_SERVICES.md) for full details, permissions, and honest local fallback behavior:
- **Vertex AI / Gemini** (`backend/app/gcp/vertex_gemini.py`): Structured JSON operational briefings & relief notices with bounded retries and deterministic fallback.
- **Cloud Firestore** (`backend/app/gcp/firestore_repo.py`, `firestore.rules`, `firestore.indexes.json`): Persistent collections + atomic `@firestore.transactional` stock/vehicle reservations + strict custom-claim security rules.
- **Cloud Storage** (`backend/app/gcp/storage_service.py`): Incident document vault with MIME (`415`), 5 MiB size (`413`), path sanitization, and V4 signed URLs.
- **Cloud Translation** (`backend/app/gcp/translation_service.py`): English (`en`), Telugu (`te`), and Hindi (`hi`) relief notices preserving numeric quantities/IDs with mandatory human-review warning.
- **Firebase Auth & Backend RBAC** (`backend/app/gcp/firebase_auth.py`): Server-enforced roles (`admin`, `controller`, `warehouse_operator`, `responder`).
- **Cloud Logging & Cloud Pub/Sub** (`backend/app/gcp/cloud_logging.py`, `backend/app/gcp/pubsub_service.py`): Redacted JSON logs, event publishing, webhook push deduplication, and DLQ routing.
- **Scoped MCP Tools** (`backend/app/mcp_server.py`): `/api/mcp/tools` and `/api/mcp/invoke` expose narrow role-gated operational tools (`get_incident_summary`, `check_warehouse_stock`, `evaluate_route_corridor`, `translate_relief_notice`).

---

## 3. Setup & Quality Commands

### Local Setup
```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

npm --prefix frontend install
npm --prefix frontend run build

# Run FastAPI serving both /api/* and built frontend SPA
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8080
```

### Complete Quality Verification Pipeline
```bash
./scripts/quality.sh
```
Individual checks:
- Backend lint & format: `.venv/bin/ruff check backend && .venv/bin/ruff format --check backend`
- Backend typecheck: `.venv/bin/mypy backend`
- Backend tests & coverage: `.venv/bin/pytest -v --cov=backend/app --cov-report=term-missing backend/tests`
- Frontend full quality gate (`eslint`, `prettier --check`, `tsc -b --noEmit`, `vitest run`, `vite build`): `npm --prefix frontend run quality`

---

## 4. Cloud Run Deployment (`asia-south1`)

```bash
docker build -t ripple-rescue:local .
docker run --rm -p 8080:8080 ripple-rescue:local

gcloud run deploy resqnet \
  --source . \
  --region asia-south1 \
  --platform managed \
  --min-instances 0 \
  --max-instances 2 \
  --cpu 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,PERSISTENCE_BACKEND=auto,GCP_LOCATION=asia-south1,VERTEX_AI_ENABLED=true,CLOUD_LOGGING_ENABLED=true,CLOUD_TRANSLATION_ENABLED=true,AUTH_REQUIRED=true"
```

Configure secrets (`GEMINI_API_KEY`, `PUBSUB_VERIFICATION_TOKEN`, etc.) via Cloud Run Secret Manager. Never commit `.env` or credentials.
