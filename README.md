# Ripple-Rescue

> **Every second matters. Every resource counts.**

Ripple-Rescue is an AI-assisted emergency response and relief supply-chain logistics platform built for **Virtual Prompt Wars**. It coordinates disaster intelligence, affected communities, warehouse inventories, response fleets, road-closure-aware routing, and human-authorised delivery planning across six collaborating specialist Python agents and a deterministic constrained optimiser.

---

## 1. Problem & Solution

During rapid-onset flooding (simulated here across the **Vijayawada–Krishna district, Andhra Pradesh**), relief coordinators face fragmented spreadsheets, blocked river crossings, damaged vehicles, and competing shortages of drinking water, food rations, and medical kits.

**Ripple-Rescue** unifies:
- **Six computational Python specialist agents** orchestrated in a deterministic 10-stage pipeline.
- **Deterministic constrained resource allocation** (never LLM-invented quantities) compared live against a **Nearest-Warehouse Baseline**.
- **Real public API integrations** (Open-Meteo weather forecasts, OpenStreetMap + Leaflet geospatial mapping, OSRM road routing) with rate-limiting, caching, and transparent deterministic fallbacks.
- **Human-in-the-loop authorisation gates** (`PENDING_APPROVAL -> APPROVED -> DISPATCHED -> IN_TRANSIT -> DELIVERED`) with atomic inventory reservation and zero negative stock.

---

## 2. Architecture

```mermaid
flowchart LR
    Intake["STG-01: Incident Intake"] --> WX["STG-02: Weather Agent (Open-Meteo)"]
    WX --> DEM["STG-03: Demand Agent"]
    DEM --> INV["STG-04: Inventory Agent"]
    INV --> FLT["STG-05: Fleet Agent"]
    FLT --> RTE["STG-06: Route Agent (OSRM + Closures)"]
    RTE --> OPT["STG-07: Deterministic Optimiser & Baseline"]
    OPT --> VAL["STG-08: Constraint Validator"]
    VAL --> DSP["STG-09: Dispatch Coordination Agent"]
    DSP --> BRF["STG-10: Operational Briefing (Optional Gemini / Template)"]
```

### Six Specialist Agents

1. **Weather Intelligence (`AGT-01`)**: Queries Open-Meteo (`temperature_2m`, `precipitation`, `precipitation_probability`, `wind_speed_10m`, `weather_code`), caches responses (`300s` TTL), classifies operational weather risk, and explicitly distinguishes forecasts from ground-level disaster confirmation.
2. **Demand Assessment (`AGT-02`)**: Evaluates each community using population, severity, vulnerability, and available local supplies; calculates transparent priority scores (`0–100`) and category deficits (`water_liters`, `food_packs`, `medical_kits`) using configurable scoring weights.
3. **Inventory Intelligence (`AGT-03`)**: Tracks available, reserved, and dispatched stock across multiple warehouses; enforces zero-negative-stock invariants and identifies regional shortages.
4. **Fleet Management (`AGT-04`)**: Tracks vehicle IDs, locations, payload capacities (`kg`), status (`AVAILABLE`, `ASSIGNED`, `EN_ROUTE`, `UNAVAILABLE`), and prevents overlapping delivery assignments. Supports live breakdown simulation and recalculation.
5. **Route Intelligence (`AGT-05`)**: Queries OSRM public demo (`lon,lat` coordinate ordering, `>= 1.05s` request spacing, GeoJSON geometry + alternatives) and checks polyline segments against simulated road closure circles; falls back cleanly to a deterministic local bypass model if OSRM is unavailable.
6. **Dispatch Coordination (`AGT-06`)**: Packages validated allocations, fleet assignments, and advisory routes into structured proposals awaiting human approval and tracks state transitions.

---

## 3. Deterministic Optimisation vs Nearest-Warehouse Baseline

Quantities and vehicle assignments are computed **exclusively by deterministic Python algorithms** (`backend/app/services/optimiser.py`), never by an LLM:
- **Unit Weights**: `1 L water = 1.0 kg`, `1 food pack = 1.2 kg`, `1 medical kit = 3.0 kg`.
- **Optimised Strategy**: Ranks communities by Demand Agent priority score, avoids corridors intersecting active simulated road closures, and packs cargo by life-safety urgency (**Medical Kits -> Drinking Water -> Food Packs**) within strict warehouse stock and vehicle capacity bounds.
- **Baseline Comparison**: Runs a Nearest-Warehouse Baseline (intake order, proportional cargo packing, nearest feasible depot) over the exact same scenario snapshot and computes actual deltas for total distance, fulfilled demand %, critical priority coverage %, and fleet utilisation %.

---

## 4. Simulated Data vs Live Public APIs

| Layer | Data Source | Live or Simulated |
|---|---|---|
| Communities, populations, severities, initial supplies | `backend/app/services/scenario_data.py` | **Simulated** (Vijayawada–Krishna flood scenario) |
| Warehouses, inventory balances, vehicles, road closures | `backend/app/services/scenario_data.py` | **Simulated** (resettable in-memory demo state) |
| Weather observations | Open-Meteo Forecast API (`open-meteo-live`) | **Live Public API** (with labelled `deterministic-fallback` on outage) |
| Road distances, ETAs, GeoJSON routes | OSRM Public Demo (`osrm-public-demo`) | **Live Public API** (with labelled `deterministic-local-fallback` on outage) |
| Map tiles | OpenStreetMap (`tile.openstreetmap.org`) | **Live Public Tiles** via React Leaflet |
| Operational briefing | Optional Google GenAI SDK (`gemini-2.5-flash`) | **Optional Live LLM** (uses `deterministic-template` when `GEMINI_API_KEY` is unset) |

---

## 5. API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service health check and persistence mode |
| `GET` | `/api/dashboard` | Full consolidated operational state |
| `GET` | `/api/incidents` | Affected communities, demand scores, and weights |
| `GET` | `/api/inventory` | Warehouse stock, reservations, dispatches, and shortages |
| `GET` | `/api/fleet` | Vehicle fleet availability, capacity, and assignments |
| `GET` | `/api/agents` | Six agent execution reports, 10-stage timeline, and briefing |
| `GET` | `/api/weather` | Weather observations (`?refresh=true` bypasses TTL cache) |
| `GET` | `/api/deliveries` | Delivery proposals and baseline vs optimised comparison |
| `GET` | `/api/routes` | Evaluated corridors and active simulated hazard zones |
| `POST` | `/api/simulation/run` | Re-run the 10-stage `EmergencyOrchestrator` pipeline |
| `POST` | `/api/simulation/scenario` | Mutate road closures, vehicle breakdowns, or scoring weights |
| `POST` | `/api/simulation/reset` | Reset scenario to clean Vijayawada–Krishna baseline |
| `POST` | `/api/deliveries/{id}/approve` | Approve proposal and atomically reserve stock & vehicle |
| `POST` | `/api/deliveries/{id}/status` | Advance delivery (`APPROVED -> DISPATCHED -> IN_TRANSIT -> DELIVERED`) |

---

## 6. Local Setup & Testing

### Prerequisites
- Python 3.12+
- Node.js 20+

### Backend & Frontend Setup

```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

cd frontend
npm install
npm run build
cd ..

# Start single-server production app on http://0.0.0.0:8080
.venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8080
```

For frontend hot-reload during development:
```bash
# Terminal 1
.venv/bin/uvicorn backend.app.main:app --reload --port 8080
# Terminal 2
npm --prefix frontend run dev
```

### Automated Tests

```bash
.venv/bin/pytest -v backend/tests
npm --prefix frontend test
```

---

## 7. Environment Variables

See `.env.example` for all supported variables:
- `APP_ENV`, `PORT` (default `8080`), `CORS_ORIGINS`
- `GEMINI_API_KEY` (optional; leave blank for 100% deterministic mode), `GEMINI_MODEL` (default `gemini-2.5-flash`)
- `OPEN_METEO_BASE_URL`, `OSRM_BASE_URL`, `EXTERNAL_API_TIMEOUT_SECONDS`, `WEATHER_CACHE_TTL_SECONDS`, `OSRM_MIN_INTERVAL_SECONDS`

---

## 8. Google Cloud Run Deployment (`asia-south1`)

Single multi-stage `Dockerfile` builds `frontend/dist` and serves both `/api/*` and the SPA from FastAPI on `0.0.0.0:$PORT`.

```bash
# Build & test locally with Docker
docker build -t ripple-rescue:local .
docker run --rm -p 8080:8080 ripple-rescue:local

# Deploy from source to Google Cloud Run (service: resqnet, region: asia-south1)
gcloud run deploy resqnet \
  --source . \
  --region asia-south1 \
  --platform managed \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 2 \
  --cpu 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,CORS_ORIGINS=https://resqnet-REGION.run.app"
```

Inject `GEMINI_API_KEY` via Cloud Run Secret Manager (`--set-secrets="GEMINI_API_KEY=gemini-api-key:latest"`) if optional Gemini summaries are desired.

---

## 9. Limitations & Responsible-Use Statement

- **Persistence**: Uses single-instance in-memory state (`SimulationStateStore`) guarded by `asyncio.Lock`. State resets when Cloud Run scales to zero or restarts; this is a demo persistence model, not durable production storage.
- **Responsible Use**: **Prototype simulation only.** No real-world emergency dispatches or external calls are made. All routes, weather readings, and allocation proposals are advisory and require human authorisation and independent field safety verification before any real-world operational use.
