# Ripple-Rescue

> **Every second matters. Every resource counts.**

Ripple-Rescue is a real-time, multi-location emergency response and relief supply-chain coordination platform. It coordinates disaster intelligence, multi-region incidents, affected communities, warehouse inventories, response fleets, road-closure-aware routing, and human-authorised delivery planning across **nine specialist Python agents**, a **deterministic constrained optimiser**, **SQLAlchemy persistence**, and a **WebSocket real-time event stream**.

---

## 1. Architecture

```mermaid
flowchart LR
    WS["WebSocket /api/ws + EventBus"] --- ORCH["EmergencyOrchestrator (9 Agents)"]
    ORCH --> A1["AGT-01: Weather Intelligence (Open-Meteo + NASA EONET)"]
    A1 --> A2["AGT-02: Emergency Assessment"]
    A2 --> A3["AGT-03: Demand Forecasting"]
    A3 --> A4["AGT-04: Inventory Intelligence"]
    A4 --> A5["AGT-05: Fleet Management"]
    A5 --> A6["AGT-06: Route Intelligence (OSRM + Closures)"]
    A6 --> A7["AGT-07: Resource Optimisation + Baseline"]
    A7 --> A8["AGT-08: Dispatch Coordination"]
    A8 --> A9["AGT-09: Monitoring & Verification + Briefing"]
    A9 --> DB["SQLite / PostgreSQL (SQLAlchemy + Migrations)"]
```

### Nine Specialist Agents

1. **Weather Intelligence (`AGT-01`)**: Queries coordinate-based Open-Meteo forecasts and the NASA EONET v3 public disaster feed; detects heavy rain, wind, and temperature hazards; caches results (`300s` TTL) and retains stale cache or labelled fallback on outages.
2. **Emergency Assessment (`AGT-02`)**: Combines incident severity, local meteorological risk multipliers, and nearby active hazards into escalation tiers.
3. **Demand Forecasting (`AGT-03`)**: Computes community drinking water, food ration, and medical kit requirements, net deficits, and transparent priority scores (`0–100`) using configurable weights.
4. **Inventory Intelligence (`AGT-04`)**: Tracks available, reserved, and dispatched stock across depots and enforces zero-negative-stock invariants.
5. **Fleet Management (`AGT-05`)**: Tracks vehicle locations, drivers, payload capacities (`kg`), status, and prevents overlapping assignments.
6. **Route Intelligence (`AGT-06`)**: Computes road routes via OSRM (`lon,lat` ordering, `>=1.05s` spacing, alternatives, GeoJSON geometry), evaluates active road closures and weather risks, and provides location-independent local bypass fallbacks on outage.
7. **Resource Optimisation (`AGT-07`)**: Runs deterministic constrained allocation across competing incidents and compares results live against a Nearest-Warehouse Baseline.
8. **Dispatch Coordination (`AGT-08`)**: Deconflicts IDs with active/completed records and packages proposals with milestone audit trails.
9. **Monitoring & Verification (`AGT-09`)**: Audits stock bounds, capacity limits, unique vehicle locks, and valid destinations before compiling the operational briefing (optional Google GenAI summary or deterministic template).

---

## 2. Multi-Location & Real-Time Capabilities

- **Global Geocoding**: Search any city, district, or place via `GET /api/geocode` (`CompositeGeocodingProvider`: Open-Meteo Geocoding primary + OpenStreetMap Nominatim fallback with rate limiting and caching).
- **Selectable Regional Scenarios** (explicitly labelled as simulated scenario seeds):
  1. `vijayawada-flood` — Vijayawada–Krishna Riverine Flood (Andhra Pradesh, India)
  2. `himachal-cyclone` — Himachal Beas Cloudburst & Landslide (Himachal Pradesh, India)
  3. `manila-typhoon` — Metro Manila & Marikina Typhoon Surge (Philippines)
- **Live Incident & Resource Authoring**: Create incidents anywhere globally, add affected communities, add warehouses, adjust depot stock, register vehicles, simulate road closures or breakdowns, approve/reject proposals, and advance delivery milestones (`PENDING_APPROVAL -> APPROVED -> DISPATCHED -> IN_TRANSIT -> DELIVERED | FAILED`).
- **Real-Time WebSocket Stream (`/api/ws`)**: Broadcasts sequenced, deduplicated domain events (`agent.progress`, `orchestration.completed`, `incident.created`, `inventory.updated`, `delivery.approved`, etc.) with 15s heartbeats and automatic client reconnection.

---

## 3. Data Sources & Persistence Transparency

| Layer | Provider / Mechanism | Classification |
|---|---|---|
| Global Geocoding | Open-Meteo Geocoding + OSM Nominatim | Live Public APIs (cached `3600s`) |
| Weather Intelligence | Open-Meteo Forecast API | Live Public API (cached `300s`, stale retention + fallback on error) |
| Public Disaster Feed | NASA EONET v3 Open Events | Live Public API (`connected=false` honestly reported when unreachable) |
| Road Routing | OSRM Public Demo + OSM Tiles | Live Estimated Routing (labelled `is_estimated=true`; local fallback on error) |
| Incidents, Depots, Fleet | SQLAlchemy ORM (`backend/app/db/`) | Simulated scenario seeds + operator entries persisted in DB |
| Operational Briefing | Google GenAI SDK (`GEMINI_API_KEY` optional) | Optional LLM summary (`deterministic-template` when unset) |

**Database Persistence Note**:
- Locally, Ripple-Rescue uses SQLite (`DATABASE_URL=sqlite:///./ripple_rescue.db`) with versioned migrations in `backend/app/db/migrations.py`.
- For production Cloud Run deployments, Cloud Run local disk is ephemeral across container restarts/scale-to-zero; set `DATABASE_URL` to a managed PostgreSQL instance (e.g., Cloud SQL) for durable multi-revision persistence.

---

## 4. Setup & Quality Gates

### Local Development

```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

npm --prefix frontend install
npm --prefix frontend run build

# Run production-style single server on http://127.0.0.1:8080
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8080
```

### Reproducible Quality & Test Commands

Run the entire backend + frontend quality pipeline with one command:
```bash
./scripts/quality.sh
```

Individual commands:
- **Backend lint & format**: `.venv/bin/ruff check backend && .venv/bin/ruff format --check backend`
- **Backend typecheck**: `.venv/bin/mypy backend`
- **Backend tests + coverage**: `.venv/bin/pytest -v --cov=backend/app --cov-report=term-missing backend/tests`
- **Frontend complete quality pipeline**: `npm --prefix frontend run quality` (runs `eslint`, `prettier --check`, `tsc -b --noEmit`, `vitest run`, and `vite build`)

---

## 5. Cloud Run Deployment (`asia-south1`)

```bash
docker build -t ripple-rescue:local .
docker run --rm -p 8080:8080 ripple-rescue:local

gcloud run deploy resqnet \
  --source . \
  --region asia-south1 \
  --platform managed \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 2 \
  --cpu 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,CORS_ORIGINS=https://resqnet-REGION.run.app,DATABASE_URL=postgresql+psycopg://..."
```

Inject `GEMINI_API_KEY` and `DATABASE_URL` via Cloud Run Secret Manager—never commit `.env` or secrets to Git.
