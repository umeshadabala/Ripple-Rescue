# Ripple-Rescue

> **Every second matters. Every resource counts.**

Ripple-Rescue is a multi-location emergency management and humanitarian relief supply-chain coordination platform designed for incident intelligence, deterministic resource optimisation, and human-authorised logistics execution. Built for operations controllers, regional dispatchers, warehouse operators, and field responders, it coordinates nine collaborating Python specialist agents across live meteorological and geographic data feeds, persistent inventory/fleet ledgers, multilingual relief advisories, and a real-time WebSocket operational command interface.

---

## Table of Contents

1. [Project Links](#project-links)
2. [Executive Overview](#executive-overview)
3. [Problem Statement & Challenge Alignment](#problem-statement--challenge-alignment)
4. [Key Capabilities](#key-capabilities)
5. [System Architecture](#system-architecture)
6. [End-to-End Operational Workflow](#end-to-end-operational-workflow)
7. [Multi-Agent System](#multi-agent-system)
8. [Resource Optimisation Methodology](#resource-optimisation-methodology)
9. [Geographic & Weather Intelligence](#geographic--weather-intelligence)
10. [Real-Time Architecture](#real-time-architecture)
11. [Google Cloud & External Integrations](#google-cloud--external-integrations)
12. [Technology Stack](#technology-stack)
13. [Repository Structure](#repository-structure)
14. [Prerequisites](#prerequisites)
15. [Local Installation & Setup](#local-installation--setup)
16. [How to Use Ripple-Rescue](#how-to-use-ripple-rescue)
17. [API Reference](#api-reference)
18. [Data Model](#data-model)
19. [Testing & Quality Assurance](#testing--quality-assurance)
20. [Code Quality Standards](#code-quality-standards)
21. [Security](#security)
22. [Accessibility](#accessibility)
23. [Docker Setup](#docker-setup)
24. [Google Cloud Run Deployment](#google-cloud-run-deployment)
25. [Troubleshooting](#troubleshooting)
26. [Data Sources, Assumptions & Limitations](#data-sources-assumptions--limitations)
27. [Performance & Reliability](#performance--reliability)
28. [Future Development](#future-development)
29. [Contributing](#contributing)
30. [Project Status](#project-status)
31. [Acknowledgements & References](#acknowledgements--references)
32. [License](#license)

---

## Project Links

> **Owner Configuration Note**: No `git remote` or deployed Cloud Run service URL is configured in the local repository workspace yet. Populate the placeholders below after pushing to GitHub and deploying to Cloud Run (`asia-south1`).

| Resource | Link / Reference |
|---|---|
| Live Application (Cloud Run) | `[Pending deployment — configure after running gcloud run deploy resqnet]` |
| GitHub Repository | `[Pending remote — configure via git remote add origin <URL>]` |
| Supporting Technical Documentation | [docs/](docs/ARCHITECTURE.md) (`ARCHITECTURE.md`, `AGENTS.md`, `API.md`, `OPTIMISATION.md`, `INTEGRATIONS.md`, `DEPLOYMENT.md`, `TESTING.md`, `SECURITY.md`, `USER_GUIDE.md`, `DATA_AND_LIMITATIONS.md`) |
| Google Cloud Matrix | [GOOGLE_SERVICES.md](GOOGLE_SERVICES.md) |
| PromptWars Evaluation Evidence | [PROMPTWARS_EVALUATION.md](PROMPTWARS_EVALUATION.md) |
| Automated QA Report | [QA_REPORT.md](QA_REPORT.md) |
| Design System Tokens | [DESIGN.md](DESIGN.md) |
| Demo Video & PromptWars Submission | `[Insert mandatory demo video and PromptWars portal URLs]` |

*(No branding logo file exists in the repository; the UI renders a vector `RR` badge paired with Lucide icons.)*

---

## Executive Overview

During acute disasters such as riverine floods, cloudbursts, or typhoons, emergency operations teams must simultaneously synthesize volatile meteorological data, rapidly changing community populations, fragmented depot inventories, vehicle payload restrictions, and blocked transport corridors. When these inputs sit in disconnected spreadsheets or uncoordinated chat tools, critical medical kits can sit unallocated while heavier cargo fills trucks bound for lower-urgency zones.

Ripple-Rescue unifies these operational threads into a single coordinate-independent platform:
1. Operators select a regional scenario or geocode any global location to create or update incidents and affected communities.
2. Nine specialist Python agents fetch weather/disaster feeds, recalculate exposure and prioritized supply deficits, check multi-warehouse inventory and vehicle availability, and query road routing around simulated closures.
3. A deterministic constrained optimiser produces feasible delivery proposals compared side-by-side against a nearest-warehouse baseline.
4. Authorized human operators review, approve (atomically reserving stock and locking vehicles), translate notices for local responders, and track delivery milestones in real time.

---

## Problem Statement & Challenge Alignment

**Selected PromptWars Vertical**: **Emergency Management | Supply Chain Logistics | Resource Optimisation | Multi-Agent Collaboration**

| Challenge Area | Problem Addressed | Ripple-Rescue Implementation | Evidence in the Codebase |
|---|---|---|---|
| Emergency Management | Fragmented severity assessment, static single-city tools, and disconnected field documents | Location-agnostic incident/community authoring, coordinate-linked weather exposure escalation, and validated evidence vault | `backend/app/agents/emergency_agent.py`, `backend/app/gcp/storage_service.py`, `frontend/src/screens/LiveIncidentsScreen.tsx` |
| Supply-Chain Logistics | Negative inventory overdraws, vehicle double-booking, and unverified delivery state jumps | Atomic reservation transactions, `VALID_DELIVERY_TRANSITIONS` state machine, and capacity enforcement | `backend/app/services/state_store.py`, `backend/app/gcp/firestore_repo.py`, `backend/app/models/domain.py` |
| Resource Optimisation | Nearest-depot dispatch wastes scarce medical kits and fleet capacity on lower-priority needs | Priority-sorted two-pass constrained allocator (`MEDICAL -> WATER -> FOOD`) vs. Nearest-Warehouse Baseline | `backend/app/services/optimiser.py`, `backend/app/agents/optimisation_agent.py` |
| Multi-Agent Collaboration | Single-prompt AI chatbots cannot guarantee numerical safety invariants or fault isolation | 9 typed specialist agents (`AGT-01`..`AGT-09`), parallel `asyncio.gather` execution, bounded timeouts, and verification gate | `backend/app/agents/orchestrator.py`, `backend/app/agents/base.py`, `backend/app/mcp_server.py` |
| Real-Time Coordination | Stale dashboards forcing manual reloads during shifting road/fleet conditions | Sequenced `EventBus` broadcasting over `/api/ws` with heartbeats, deduplication, reconnect backoff, and Pub/Sub hook | `backend/app/services/event_bus.py`, `backend/app/gcp/pubsub_service.py`, `frontend/src/hooks/useRealtimeEvents.ts` |

---

## Key Capabilities

| Capability | Purpose & Mechanism | Inputs & Outputs | Data Classification |
|---|---|---|---|
| **Multi-Location Incident Management** | Create/update incidents & communities anywhere globally without server restarts; inspect 3 prebuilt India & Philippines scenarios | Coordinates, severity (`0.05–1.0`), population -> `EmergencyIncident`, `AffectedCommunity` | Default seeds labelled `scenario-sample`; UI/API entries labelled `manual-entry` |
| **Geospatial Visualisation** | Interactive Leaflet + OpenStreetMap view (`TacticalMap.tsx`) showing depots, incidents, communities, vehicles, OSRM routes, road closures, and EONET pins + textual alternative view | Latitude/longitude polygons, route GeoJSON geometries -> Interactive map + accessible summary table | OSM tiles live; routes estimated (`is_estimated=true`); scenarios/vehicle tracks simulated |
| **Weather Intelligence (`AGT-01`)** | Queries Open-Meteo forecasts + NASA EONET v3 natural events; classifies heavy rain, gale wind, heat/frost, and thunderstorms | Incident & community coordinates -> `WeatherObservation`, `DisasterFeedStatus` | Live Open-Meteo/EONET APIs (`300s` TTL cache); stale cache or `deterministic-fallback` if offline |
| **Demand & Exposure Scoring (`AGT-02`, `AGT-03`)** | Computes weather-adjusted incident tiers and transparent `0–100` priority rankings using configurable weights (`severity`, `vulnerability`, `population`, `deficit`) | Population, net deficits, weights -> `CommunityDemandAssessment` + rationale | Deterministic math over operator/scenario inputs |
| **Warehouse Inventory & Fleet Ops (`AGT-04`, `AGT-05`)** | Tracks `available`, `reserved`, `dispatched` supplies across depots and `AVAILABLE`/`ASSIGNED`/`EN_ROUTE`/`UNAVAILABLE` fleet capacity with breakdown simulation | Depot bundles & vehicle capacities -> Stock ledgers & breakdown impacts | Scenario seeds or manual entries persisted in DB |
| **Risk-Aware Routing (`AGT-06`)** | Calls OSRM (`lon,lat`) with `>=1.05s` spacing, avoids simulated hazard circles via alternatives/perpendicular detours, falls back cleanly on outage | Origin/dest coordinates + active `HazardZone` circles -> `RouteAssessment` | Estimated OSRM road routes or `deterministic-local-fallback` (Haversine `1.32x`) |
| **Resource Optimisation (`AGT-07`)** | Constrained priority allocation compared against Nearest-Warehouse Baseline with real calculated deltas | Demands, stock, fleet, routes -> `DeliveryProposal` + `OptimisationComparison` | 100% deterministic calculation; zero hardcoded metrics |
| **Dispatch Workflow & Tracking (`AGT-08`, `AGT-09`)** | Human approval (`PENDING_APPROVAL -> APPROVED`), status progression (`DISPATCHED -> IN_TRANSIT -> DELIVERED | FAILED`), and rejection | Validated state transitions -> Locked reservations, milestones, and `OperationalBriefing` | Internal ledger transitions; no external real-world dispatch |
| **Incident Evidence Vault** | Multipart upload/download of validated documents (`txt`, `csv`, `json`, `pdf`, `png`, `jpg`, <= 5 MiB) scoped per incident | File stream -> GCS private object + V4 signed URL (or `./data/documents` vault) | Operator uploaded artifacts |
| **Multilingual Relief Notices** | Vertex AI/deterministic English drafting + Cloud Translation into **English (`en`)**, **Telugu (`te`)**, and **Hindi (`hi`)** preserving numeric quantities/IDs | Deterministic proposal facts -> Translated notice + `requires_human_review=true` | Cloud Translation v3 or offline token-preserving glossary |
| **Real-Time & Audit Trail** | Live WebSocket stream (`/api/ws`), Pub/Sub webhook (`POST /api/events/pubsub`), and paginated audit trail (`/api/audit-logs`) | Domain mutations -> Sequenced `RealtimeEvent` + `AuditLogEntry` | Live session event telemetry + persisted database history |

---

## System Architecture

Deep-dive documentation: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React 18 + Vite 6 + Leaflet)"]
        SCREENS["6 Lazy-Loaded Operational Screens"]
        WS_UI["useRealtimeEvents (/api/ws Client)"]
        API_UI["apiClient (AbortController + RBAC Role Header)"]
    end

    subgraph Backend["FastAPI Application (Python 3.12)"]
        MW["SecurityHeaders + RequestID + 413 MaxBodySize Middleware"]
        API["REST & WebSocket Router (/api/*) + require_roles RBAC"]
        MCP["RippleRescueMCPServer (/api/mcp/*)"]
        STORE["SimulationStateStore (asyncio.Lock)"]
        BUS["EventBus (Sequence History + Sink)"]
        ORCH["EmergencyOrchestrator (AGT-01..AGT-09)"]
    end

    subgraph External["Public Intelligence Providers"]
        OM["Open-Meteo Weather & Geocoding"]
        NOM["OSM Nominatim Fallback"]
        OSRM["OSRM Public Demo"]
        EONET["NASA EONET v3"]
    end

    subgraph GoogleCloud["Google Cloud Adapters (backend/app/gcp/)"]
        VAI["Vertex AI / Gemini"]
        FS["Cloud Firestore + firestore.rules"]
        GCS["Cloud Storage"]
        GTR["Cloud Translation"]
        FBA["Firebase Auth"]
        CLOG["Cloud Logging"]
        PUB["Cloud Pub/Sub + DLQ"]
    end

    SQL["SQLAlchemy (SQLite / PostgreSQL)"]

    API_UI --> MW --> API
    WS_UI <--> API
    API --> STORE & MCP & GCS & GTR & FBA & PUB
    STORE --> BUS --> PUB
    STORE --> ORCH --> External & VAI
    STORE --> FS & SQL
    MW --> CLOG
```

- **Frontend (`frontend/src/`)**: Uses `React.lazy` screen splitting with `vite.config.ts` manual chunk separation (`react-vendor`, `leaflet`, `lucide`). All 6 operational workspaces share state synchronized via `apiClient` and `useRealtimeEvents`.
- **Backend (`backend/app/`)**: Separates domain/API schemas (`models/`), persistence (`db/repository.py` unifying SQLAlchemy and Firestore), external API adapters (`providers/`), specialist agents (`agents/`), Google Cloud adapters (`gcp/`), and constrained optimisation (`services/optimiser.py`).
- **Concurrency & Persistence**: Single-instance state mutations execute under `SimulationStateStore._lock` (`asyncio.Lock`) and commit snapshots through `PersistenceRepository` (auto-selecting Firestore when configured with credentials, otherwise SQLite/PostgreSQL).

---

## End-to-End Operational Workflow

Deep-dive sequence & operator guide: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

```mermaid
sequenceDiagram
    actor Op as Controller / Operator
    participant UI as Ripple-Rescue UI
    participant API as FastAPI + RBAC
    participant ORCH as EmergencyOrchestrator (9 Agents)
    participant OPT as Deterministic Optimiser
    participant DB as Firestore / SQLite
    actor Resp as Field Responder

    Op->>UI: 1. Geocode city / select scenario region
    UI->>API: GET /api/geocode?q=...
    Op->>UI: 2. Create incident & affected community
    UI->>API: 3. POST /api/incidents (Pydantic validated + RBAC)
    API->>ORCH: 4. Trigger 9-agent pipeline
    ORCH->>ORCH: 5-9. Weather -> Emergency -> Demand -> Parallel(Inventory, Fleet, Routes)
    ORCH->>OPT: 10. Compute priority allocation vs baseline
    OPT-->>ORCH: Validated candidate proposals
    ORCH->>DB: Persist run trace & staged PENDING_APPROVAL proposals
    API-->>UI: Broadcast orchestration.completed via /api/ws
    Op->>UI: 11-12. Inspect route/rationale -> Click Approve
    UI->>API: POST /api/deliveries/{id}/approve
    API->>DB: Atomic stock reservation & vehicle lock
    Resp->>UI: 13-15. Advance DISPATCHED -> IN_TRANSIT -> DELIVERED
    UI->>API: POST /api/deliveries/{id}/status (updates community stock & audit log)
```

- **Automated Steps**: Location geocoding, weather/disaster retrieval, exposure/demand computation, parallel inventory/fleet/route checking, baseline comparison, constraint verification (`AGT-09`), and WebSocket event emission execute automatically.
- **Human-Authorised Gates**: Delivery approval (`PENDING_APPROVAL -> APPROVED`), rejection, delivery milestone updates, warehouse stock overrides, road closure toggles, and machine-translated notice confirmation require explicit human action.
- **Simulated Steps**: Scenario seed populations/inventories/hazards (`scenario_data.py`), simulated vehicle breakdown toggles, custom simulated road closures, and simulated `IN_TRANSIT` vehicle midpoint coordinates (`is_simulated=true`).

---

## Multi-Agent System

Deep-dive agent architecture: [docs/AGENTS.md](docs/AGENTS.md).

```mermaid
flowchart LR
    A1["AGT-01: Weather Intelligence"] --> A2["AGT-02: Emergency Assessment"]
    A2 --> A3["AGT-03: Demand Forecasting"]
    A3 --> A4["AGT-04: Inventory Intelligence"]
    A3 --> A5["AGT-05: Fleet Management"]
    A3 --> A6["AGT-06: Route Intelligence"]
    A4 & A5 & A6 --> A7["AGT-07: Resource Optimisation"]
    A7 --> A8["AGT-08: Dispatch Coordination"]
    A8 --> A9["AGT-09: Monitoring & Verification"]
```

- **Execution Model**: `execute_agent_step()` (`backend/app/agents/base.py`) binds per-agent execution IDs (`agent_execution_id_ctx`), emits `agent.progress` events, measures `duration_ms` with `time.perf_counter()`, enforces `asyncio.wait_for(..., timeout=15.0)`, and isolates agent failures into `AgentExecutionReport` records (`COMPLETED`, `DEGRADED`, or `FAILED`).
- **Concurrency & Dependencies**: After sequential meteorological -> exposure -> demand scoring, `AGT-04` (Inventory), `AGT-05` (Fleet), and `AGT-06` (Route I/O) run concurrently via `asyncio.gather`. `AGT-01` and `AGT-06` each perform `max_retries=1` on transient API errors.
- **Deterministic Core vs. LLM Reasoning**: Resource allocation, stock deductions, capacity checks, and invariant audits are 100% deterministic Python. Optional Vertex AI / Gemini calls (`AGT-09` briefing & notice drafting) receive pre-validated summaries with strict Pydantic output parsing (`StructuredBriefingPayload`) and never alter stock, routes, or quantities.
- **Permissioned Interoperability**: `RippleRescueMCPServer` (`backend/app/mcp_server.py`) exposes 4 narrow role-scoped JSON Schema tools (`get_incident_summary`, `check_warehouse_stock`, `evaluate_route_corridor`, `translate_relief_notice`).

---

## Resource Optimisation Methodology

Deep-dive math & equations: [docs/OPTIMISATION.md](docs/OPTIMISATION.md).

1. **Community Deficit & Priority (`AGT-03`)**: Computes gross needs from population and weather/hazard-adjusted severity (`water = 2.2 + 0.9*sev` L/person, `food = 0.75 + 0.28*sev` packs/person, `medical = 0.025 + 0.028*sev` kits/person), subtracts on-hand community stock, and normalizes priority score `0–100` using configurable `DemandWeights`.
2. **Constrained Two-Pass Heuristic (`optimiser.py`)**:
   - Processes communities sorted descending by `priority_score` across two passes (Pass 1 ensures broad critical coverage across competing incidents; Pass 2 allocates remaining fleet/stock for partial deficits).
   - Evaluates feasible `(warehouse, AVAILABLE vehicle, unobstructed route)` candidates using:
     `Score = (45.0 * med + 2.2 * water + 1.4 * food) - 800 * I(detour) - weather_penalty - 120.0 * distance_km - 0.35 * unused_capacity_kg`
   - Packs cargo strictly in order `Medical Kits (6.0 kg) -> Water (1.0 kg) -> Food (2.5 kg)` bounded by `min(deficit, available_stock, remaining_vehicle_capacity)`.
3. **Invariant Guarantees**: Eliminates negative inventory, prevents vehicle over-capacity or double assignment, excludes `intersects_hazard` corridors, and re-verifies every proposal in `AGT-09`.
4. **Honest Baseline Comparison**: `_run_nearest_warehouse_baseline` processes communities in intake order from the nearest feasible warehouse using proportional cargo packing. Both strategies pass through the identical `_compute_metrics` function — zero benchmark deltas are hardcoded.

---

## Geographic & Weather Intelligence

Deep-dive provider specs: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

- **Weather (`OpenMeteoWeatherProvider`)**: Fetches temperature, precipitation (`mm`), precipitation probability (`%`), wind speed (`km/h`), and WMO weather codes for each incident/community coordinate (`300s` TTL cache, `8.0s` timeout). On outage, serves cached readings marked `is_stale=true` or labelled `deterministic-fallback`.
- **Geocoding (`CompositeGeocodingProvider`)**: Queries Open-Meteo Geocoding first and cascades automatically to OpenStreetMap Nominatim (`User-Agent: Ripple-Rescue/1.0`, `3600s` cache, `>=1.05s` spacing).
- **Routing (`OSRMRoutingProvider`)**: Sends `lon,lat` queries to OSRM (`alternatives=true`, `>=1.05s` spacing). Tests polylines via geometric `point_to_segment_distance_km` against active circular `HazardZone` closures, generates perpendicular bypass waypoints on obstruction, and falls back to Haversine `1.32x` local estimation if OSRM fails.
- **Calculated Route vs. Verified Road Condition**: Every route carries `is_estimated=true` and an explicit `safety_disclaimer` noting that OSRM routes represent graph geometry estimates, not verified live bridge/flood passability. Simulated road closures and `EONET` disaster alerts are visually separated on [TacticalMap.tsx](frontend/src/components/TacticalMap.tsx).

---

## Real-Time Architecture

Implemented in `backend/app/services/event_bus.py`, `backend/app/api/routes.py` (`/api/ws`), and `frontend/src/hooks/useRealtimeEvents.ts`:
- **Transport**: Native FastAPI WebSocket streaming JSON `RealtimeEvent` frames (`event_id`, `sequence`, `event_type`, `timestamp`, `payload`) plus `15.0s` `heartbeat` frames.
- **Event Types**: `connection.established`, `heartbeat`, `agent.progress`, `orchestration.completed`, `scenario.switched`, `scenario.reset`, `incident.created`, `incident.updated`, `weather.updated`, `inventory.updated`, `fleet.updated`, `routes.recalculated`, `delivery.approved`, `delivery.rejected`, `delivery.status_changed`.
- **Reliability & Protection**: Bounded in-memory event history (`100`), bounded `Set` tracking `300` seen `event_id` keys on the client to ignore duplicates, and exponential reconnection backoff (`1s`, `2s`, `4s` up to `10s` max).
- **Vehicle Location Honesty**: No real GPS telemetry stream exists; stationary fleet uses `tracking_mode="depot-standby"`, and `IN_TRANSIT` advances inside `state_store.py` compute an explicitly labelled `tracking_mode="simulated-position"` midpoint.

---

## Google Cloud & External Integrations

Full credentials, IAM roles, and test evidence: [GOOGLE_SERVICES.md](GOOGLE_SERVICES.md).

| Service | Purpose | Implementation | Configuration Required | Status in Repo |
|---|---|---|---|---|
| **Vertex AI / Gemini** | Operational briefing summarization & English relief notice drafting | `backend/app/gcp/vertex_gemini.py` | `VERTEX_AI_ENABLED=true` + `GCP_PROJECT_ID` + ADC (or `GEMINI_API_KEY`) | SDK adapter & timeout/schema fallback tested; no live ADC in local sandbox |
| **Cloud Firestore** | Durable multi-revision state, audit logs & atomic delivery reservations | `backend/app/gcp/firestore_repo.py`, `firestore.rules`, `firestore.indexes.json` | `GCP_PROJECT_ID` + ADC (`PERSISTENCE_BACKEND=auto` or `firestore`) | Repo & transaction behavior tested via boundary fakes; fallback to SQLite active |
| **Cloud Storage** | Private incident evidence upload/download & V4 signed URLs | `backend/app/gcp/storage_service.py` | `GCS_DOCUMENTS_BUCKET` + `GCP_PROJECT_ID` + ADC | MIME/size/traversal & mocked GCS verified; local private vault fallback active |
| **Cloud Logging** | Structured JSON logs with `request_id`, `incident_id`, `agent_execution_id` & redaction | `backend/app/gcp/cloud_logging.py` | `CLOUD_LOGGING_ENABLED=true` + ADC | Formatter & redaction verified live; JSON stdout works without credentials |
| **Cloud Translation** | Token-preserving EN/TE/HI emergency dispatch notices | `backend/app/gcp/translation_service.py` | `CLOUD_TRANSLATION_ENABLED=true` + `GCP_PROJECT_ID` + ADC | Mocked API v3 + offline glossary verified |
| **Firebase Auth & RBAC** | Custom-claim JWT verification & 4-role backend authorization | `backend/app/gcp/firebase_auth.py` | `AUTH_REQUIRED=true` + `FIREBASE_PROJECT_ID` (or ADC) | Mocked JWT & role 401/403 verified; dev-role header mode active locally |
| **Cloud Pub/Sub** | Domain event publishing & idempotent push webhook + DLQ | `backend/app/gcp/pubsub_service.py` | `GCP_PROJECT_ID`, `PUBSUB_TOPIC_ID`, optional `PUBSUB_VERIFICATION_TOKEN` | Publisher, push dedup & DLQ tested; falls back to in-process `EventBus` |
| **Cloud Run & Secret Manager** | Single-container FastAPI + SPA hosting & injected secret env vars | `Dockerfile`, `.env.example`, [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | GCP project, billing, `gcloud` CLI | Multi-stage `Dockerfile` ready; local Colima daemon inactive (`gcloud` not installed) |
| **Open-Meteo / Nominatim / OSRM / EONET** | Weather, global geocoding, estimated road routing, disaster alerts | `backend/app/providers/` | None (optional base URLs configurable in `.env`) | Implemented & cached with graceful offline fallbacks |

---

## Technology Stack

Versions below are verified verbatim against [requirements.txt](requirements.txt), [frontend/package.json](frontend/package.json), [pyproject.toml](pyproject.toml), and [Dockerfile](Dockerfile).

### Backend, Persistence & Google Cloud
| Component | Package / Tool | Version / Spec |
|---|---|---|
| Language & Web API | Python / FastAPI / Uvicorn | `3.12` / `0.115.6` / `uvicorn[standard]==0.34.0` |
| Validation & Config | Pydantic / pydantic-settings | `2.10.4` / `2.7.1` |
| HTTP Client & Forms | HTTPX / python-multipart | `0.28.1` / `0.0.20` |
| ORM & Relational DB | SQLAlchemy (SQLite default / PostgreSQL) | `2.0.38` |
| Google GenAI & Cloud SDKs | `google-genai` (`1.2.0`), `google-cloud-firestore` (`2.20.1`), `google-cloud-storage` (`2.19.0`), `google-cloud-logging` (`3.11.4`), `google-cloud-translate` (`3.19.0`), `google-cloud-pubsub` (`2.28.0`), `firebase-admin` (`6.6.0`) | Official SDKs in `requirements.txt` |

### Frontend, Maps, Quality, Testing & Deployment
| Component | Package / Tool | Version Spec |
|---|---|---|
| UI Framework & Icons | React / React DOM / Lucide React | `^18.3.1` / `^18.3.1` / `^0.468.0` |
| Mapping | Leaflet / React Leaflet | `^1.9.4` / `^4.2.1` |
| Styling & Build | Tailwind CSS v4 (`@tailwindcss/vite`) / Vite / TypeScript | `^4.0.0` / `^6.0.6` / `^5.7.2` |
| Backend Testing & QA | `pytest==8.3.4`, `pytest-asyncio==0.25.2`, `pytest-cov==7.1.0`, `ruff==0.17.6`, `mypy==1.15.0`, `pip-audit==2.8.0` | Enforced in `scripts/quality.sh` |
| Frontend Testing & QA | `vitest@^2.1.8`, `@testing-library/react@^16.1.0`, `@testing-library/user-event@^14.6.14`, `axe-core@^4.14.1`, `vitest-axe@^0.1.0`, `eslint@^9.39.5`, `eslint-plugin-jsx-a11y@^6.10.2`, `prettier@^3.10.2`, `jsdom@^25.0.1` | Enforced in `frontend/package.json` |
| Container Base Images | `node:20-alpine` (build stage), `python:3.12-slim` (runtime stage) | `Dockerfile` |

---

## Repository Structure

```text
Ripple_Rescue/
├── .dockerignore                  # Excludes caches, .env, DB files, node_modules from container builds
├── .env.example                   # Placeholder environment configuration (no real credentials)
├── .gitignore                     # Ignores venvs, node_modules, dist, DBs, local data vault, .env
├── DESIGN.md                      # UI design tokens and layout specifications
├── Dockerfile                     # Multi-stage Node 20 -> Python 3.12 runtime for Cloud Run
├── GOOGLE_SERVICES.md             # Complete Google Cloud service matrix & IAM setup
├── PROMPTWARS_EVALUATION.md       # Evidence mapped to all 7 PromptWars scoring dimensions
├── QA_REPORT.md                   # Reproducible test execution log, coverage & environment limits
├── QUALITY_BASELINE.md            # Pre-upgrade audit baseline metrics
├── README.md                      # Primary technical and user documentation (this file)
├── firestore.indexes.json         # Composite Firestore indexes for deliveries, audit_logs, incidents
├── firestore.rules                # Least-privilege Firestore security rules authored for RBAC
├── pyproject.toml                 # Ruff (with Bandit S rules), Mypy strict config, Pytest settings
├── requirements.txt               # Pinned Python dependencies
├── backend/
│   ├── app/
│   │   ├── agents/                # 9 specialist agents + base.py (timeouts/traces) + orchestrator.py
│   │   ├── api/routes.py          # FastAPI REST endpoints + /api/ws WebSocket stream
│   │   ├── core/                  # Pydantic Settings, logger setup, SlidingWindowRateLimiter
│   │   ├── db/                    # PersistenceRepository protocol, SQLAlchemy ORM & migrations
│   │   ├── gcp/                   # Adapters: Vertex/Gemini, Firestore, GCS, Logging, Translation, Auth, Pub/Sub
│   │   ├── models/                # Domain entities (domain.py) and HTTP request/response schemas (api.py)
│   │   ├── providers/             # Open-Meteo weather/geocoding, Nominatim, OSRM routing, NASA EONET
│   │   ├── services/              # Constrained optimiser, state_store, event_bus, scenario seeds
│   │   ├── main.py                # FastAPI factory, security/request-ID/body-size middleware, SPA fallback
│   │   └── mcp_server.py          # RBAC-scoped MCP tool registry and invocation handler
│   └── tests/                     # 5 Pytest test suites (44 tests covering unit, API, GCP, RBAC, concurrency)
├── docs/                          # Modular deep-dive guides (Architecture, Agents, API, Optimisation, etc.)
├── frontend/
│   ├── eslint.config.js           # TypeScript, React Hooks, and jsx-a11y rules
│   ├── vite.config.ts             # Build chunk splitting (react-vendor, leaflet, lucide) & dev proxy
│   └── src/
│       ├── api/client.ts          # Typed fetch wrapper with AbortSignal & X-Dev-Role header
│       ├── components/            # TacticalMap, LocationSearchInput, StatusBadge
│       ├── hooks/                 # useRealtimeEvents WebSocket reconnect & dedup hook
│       ├── screens/               # 6 lazy-loaded operational workspaces
│       ├── types/api.ts           # TypeScript interfaces aligned with FastAPI Pydantic models
│       ├── App.test.tsx           # Frontend functional integration tests (6 tests)
│       └── Accessibility.test.tsx # Automated axe-core checks across all 6 screens (6 tests)
└── scripts/
    └── quality.sh                 # Single reproducible quality & secret-hygiene pipeline
```

---

## Prerequisites

- **OS**: macOS or Linux (tested on macOS Python `3.12.16` and `node:20-alpine` / `python:3.12-slim` container definitions).
- **Python**: `3.12` with `venv` and `pip`.
- **Node.js & npm**: Node.js `20.x` (matches `Dockerfile` Stage 1) and `npm`.
- **Git**: For cloning and branch management (`main`).
- **Optional**: Docker (or Colima) for local container verification; `gcloud` & `firebase` CLI plus a billing-enabled Google Cloud project for cloud deployment.
- **No-Key Default**: All core workflows (map, Open-Meteo, geocoding, NASA EONET, OSRM, SQLite persistence, deterministic optimiser, offline translation glossary, local evidence vault, dev RBAC) work out of the box without any API keys.

---

## Local Installation & Setup

### 1. Clone & Configure Environment
```bash
git clone <YOUR_REPOSITORY_URL>
cd Ripple_Rescue
cp .env.example .env
```

### 2. Backend & Frontend Dependencies
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

npm --prefix frontend install
npm --prefix frontend run build
```

### 3. Environment Variables Reference (`.env.example`)

| Variable | Required | Purpose & Default | Credentials Needed? |
|---|---|---|---|
| `APP_ENV` | No | `development` or `production` | No |
| `PORT` | No | HTTP listen port (`8080` default; injected by Cloud Run) | No |
| `CORS_ORIGINS` | No | Comma-separated allowed origins (`http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080`) | No |
| `MAX_REQUEST_BODY_BYTES` | No | HTTP body limit (`6291456` = 6 MiB) | No |
| `PERSISTENCE_BACKEND` | No | `auto`, `firestore`, or `sqlite` (default `auto`) | Firestore needs `GCP_PROJECT_ID` + ADC |
| `DATABASE_URL` | No | SQLAlchemy URL (`sqlite:///./ripple_rescue.db` default) | Managed Postgres needs DB URL |
| `GCP_PROJECT_ID` | Only for live GCP | Google Cloud Project ID | Required for live Firestore/GCS/Vertex/Translation/PubSub |
| `GCP_LOCATION` | No | Cloud region (`asia-south1` default) | No |
| `FIRESTORE_DATABASE` | No | Firestore database ID (`(default)`) | Uses GCP ADC |
| `GCS_DOCUMENTS_BUCKET` | Optional | Private GCS bucket name (empty = local `./data/documents` vault) | Yes (ADC + IAM) |
| `PUBSUB_TOPIC_ID` / `PUBSUB_DLQ_TOPIC_ID` / `PUBSUB_VERIFICATION_TOKEN` | Optional | Cloud Pub/Sub event & dead-letter topics + webhook token | Needed for live Pub/Sub |
| `CLOUD_LOGGING_ENABLED` | No | `true` enables Cloud Logging client; `false` logs JSON to stdout | Live Cloud Logging uses ADC |
| `CLOUD_TRANSLATION_ENABLED` | No | `true` calls Cloud Translation v3; `false` uses token-safe glossary | Yes (ADC + `GCP_PROJECT_ID`) |
| `AUTH_REQUIRED` / `ALLOW_DEV_ROLE_HEADERS` / `FIREBASE_PROJECT_ID` | Prod: Yes | Enforces Bearer Firebase JWT (`true` / `false` in prod) | Yes (`FIREBASE_PROJECT_ID` / ADC) |
| `VERTEX_AI_ENABLED` / `GEMINI_API_KEY` / `GEMINI_MODEL` | Optional | Enables Vertex AI (`vertexai=True`) or Gemini API key (`gemini-2.5-flash`) | Optional (`GEMINI_API_KEY` or ADC) |
| `OPEN_METEO_BASE_URL`, `OPEN_METEO_GEOCODING_URL`, `NOMINATIM_GEOCODING_URL`, `OSRM_BASE_URL`, `DISASTER_FEED_URL` | No | Configurable public provider endpoints | No |
| `EXTERNAL_API_TIMEOUT_SECONDS`, `WEATHER_CACHE_TTL_SECONDS`, `GEOCODE_CACHE_TTL_SECONDS`, `DISASTER_FEED_CACHE_TTL_SECONDS`, `OSRM_MIN_INTERVAL_SECONDS`, `GEOCODE_MIN_INTERVAL_SECONDS` | No | Timeouts (`8.0s`), cache TTLs (`300s`/`3600s`), API spacing (`1.05s`) | No |

### 4. Start & Verify Locally
SQLite schema migrations (`schema_migrations`) initialize automatically on startup (`DatabaseRepository`). Run the unified single-port FastAPI + built SPA server:
```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8080
```
For frontend hot-reload development (`:5173` proxying `/api` to `:8080`):
```bash
npm --prefix frontend run dev
```
Quick health check:
```bash
curl -s http://127.0.0.1:8080/api/health
```

---

## How to Use Ripple-Rescue

Step-by-step operator instructions live in [docs/USER_GUIDE.md](docs/USER_GUIDE.md). Summary across the six screens:
1. **Command Centre**: View 5 operational KPIs, toggle Leaflet/Textual map views, approve/reject top proposals, inspect Optimised vs. Baseline metrics, and watch live `agent.progress` notifications.
2. **Live Incidents**: Geocode any global place to create new incidents or communities, tune demand priority weights, and upload/download incident reports in the Evidence Vault (`Cloud Storage` / private fallback).
3. **Resource Inventory**: Track aggregate `Available`, `Reserved`, and `Dispatched` supplies, add new warehouses anywhere globally, and edit stock levels (`warehouse_operator`/`controller`/`admin`).
4. **Fleet Operations**: Register response vehicles bound to home depots and toggle vehicle breakdown simulations (`toggle_vehicle_breakdown`) to trigger automatic route/allocation recalculation.
5. **Delivery Planning**: Toggle or add simulated flood road closures, filter and paginate delivery proposals, approve/reject proposals, step through delivery milestones (`APPROVED -> DISPATCHED -> IN_TRANSIT -> DELIVERED | FAILED`), and draft/translate EN/TE/HI relief notices with mandatory human verification.
6. **AI Agent Network**: Audit the 9-agent dependency pipeline, timings, warnings, executive briefing, execution trace history, paginated audit log, and live Google Cloud integration status matrix (`/api/gcp/status`).

---

## API Reference

Every FastAPI REST endpoint (`GET`, `POST`, `PUT`, `PATCH`), Pydantic validation contract, RBAC role requirement, status code, and WebSocket `/api/ws` schema is documented in full in [docs/API.md](docs/API.md). Core groups:
- **System & Cloud Status**: `GET /api/health`, `GET /api/auth/me`, `GET /api/gcp/status`, `GET /api/audit-logs`, `GET /api/events/history`
- **Multi-Location & Simulation**: `GET /api/geocode`, `GET /api/scenarios`, `POST /api/scenarios/switch`, `GET /api/dashboard`, `POST /api/simulation/run`, `POST /api/simulation/scenario`, `POST /api/simulation/reset`
- **Incidents, Inventory & Fleet**: `GET/POST /api/incidents`, `PATCH /api/incidents/{id}`, `POST /api/communities`, `GET /api/inventory`, `POST /api/warehouses`, `PUT /api/warehouses/{id}/stock`, `GET /api/fleet`, `POST /api/vehicles`, `GET /api/weather`, `GET /api/routes`, `GET /api/agents`
- **Deliveries, Documents, Translation, Pub/Sub & MCP**: `GET /api/deliveries`, `POST /api/deliveries/{id}/approve`, `POST /api/deliveries/{id}/reject`, `POST /api/deliveries/{id}/status`, `POST /api/translate`, `POST /api/briefing/draft-notice`, `GET/POST /api/documents`, `GET /api/documents/{id}/download`, `POST /api/events/pubsub`, `GET /api/mcp/tools`, `POST /api/mcp/invoke`

---

## Data Model

Database tables (`backend/app/db/models.py`) and Pydantic contracts (`backend/app/models/domain.py`):

```mermaid
erDiagram
    EMERGENCY_INCIDENT ||--o{ AFFECTED_COMMUNITY : "has_sectors"
    EMERGENCY_INCIDENT ||--o{ DELIVERY_PROPOSAL : "triggers"
    WAREHOUSE ||--o{ VEHICLE : "homes"
    WAREHOUSE ||--o{ DELIVERY_PROPOSAL : "sources"
    AFFECTED_COMMUNITY ||--o{ DELIVERY_PROPOSAL : "receives"
    VEHICLE ||--o| DELIVERY_PROPOSAL : "assigned_to"
    ORCHESTRATION_RUN ||--o{ AUDIT_LOG : "recorded_alongside"
```

- Entities enforce coordinate bounds (`lat` -90..90, `lon` -180..180), non-negative `SupplyBundle` quantities, positive vehicle `capacity_kg`, and strict UTC ISO-8601 timestamps.
- `FirestoreRepository` mirrors these entities into `app_settings`, `incidents`, `affected_communities`, `warehouses`, `vehicles`, `hazards`, `deliveries`, `agent_runs`, and `audit_logs` collections guarded by [firestore.rules](firestore.rules).

---

## Testing & Quality Assurance

See [docs/TESTING.md](docs/TESTING.md) and [QA_REPORT.md](QA_REPORT.md) for detailed test breakdowns. Run the single unified verification command:
```bash
./scripts/quality.sh
```
**Latest Verified Results (observed on commit `e14f788`)**:
- **Backend Pytest & Coverage**: **44 passed, 0 failed** in `92.43s` — **92% statement coverage** (`3,434` statements, `262` missed across `backend/app/`).
- **Frontend Unit & Accessibility Tests**: **12 passed, 0 failed** (`App.test.tsx`: 6 tests; `Accessibility.test.tsx`: 6 `axe-core` screen audits passing with 0 violations; `jsdom` `color-contrast` disabled).
- **Production Vite Build**: Code-split production bundle built in `715 ms` (`index` `20.22 kB`, `react-vendor` `142.94 kB`, `leaflet` `155.29 kB`, lazy routes `8.28–19.68 kB`).

---

## Code Quality Standards

- **Backend**: `.venv/bin/ruff check backend`, `.venv/bin/ruff format --check backend` (Bandit `S` security rules + line-length 100), and `.venv/bin/mypy backend` (`disallow_untyped_defs = true` across 55 files).
- **Frontend**: `npm --prefix frontend run quality` executes `eslint .` (`typescript-eslint`, `react-hooks`, `jsx-a11y`), `prettier --check`, `tsc -b --noEmit`, `vitest run`, and `vite build`.

---

## Security

Full details: [docs/SECURITY.md](docs/SECURITY.md).
- **Authentication & Backend RBAC**: `FirebaseAuthVerifier` + `require_roles(...)` enforces `admin`, `controller`, `warehouse_operator`, and `responder` permissions server-side.
- **Database Rules & Indexes**: [firestore.rules](firestore.rules) enforces custom-claim RBAC, immutable creation fields, and backend-only `audit_logs`/`agent_runs`.
- **Input, Upload, Body & Rate Limits**: Strict Pydantic models, `413` body cap (`6 MiB`), `SlidingWindowRateLimiter` (`30 req/60s`), upload allowlist (`415` / `413`), and narrow role-scoped MCP tools (`mcp_server.py`).
- **No Unfounded Compliance Claims**: No formal security penetration certification is claimed; report vulnerabilities privately to repository maintainers without posting secrets.

---

## Accessibility

- Uses semantic HTML landmarks (`<aside>`, `<header>`, `<nav aria-label="Primary">`, `<main id="main-workspace">`), skip link, visible keyboard focus styles, `aria-live="polite"` notifications, `role="alert"` validation messages, `StatusBadge` text labels alongside colors, CSS `prefers-reduced-motion`, and an accessible tabular summary toggle in `TacticalMap.tsx`.
- Automated checks via `axe-core` (`frontend/src/Accessibility.test.tsx`) report 0 structural/ARIA/label violations across all 6 screens. Automated scans do not replace manual WCAG 2.1 AA contrast and screen-reader testing in a live browser, so formal WCAG compliance is not claimed.

---

## Docker Setup

### Local Container
```bash
docker build -t ripple-rescue:local .
docker run --rm -p 8080:8080 -e APP_ENV=production ripple-rescue:local
curl -s http://127.0.0.1:8080/api/health
```

---

## Google Cloud Run Deployment

Complete deployment instructions: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

```bash
firebase deploy --only firestore:rules,firestore:indexes
gcloud run deploy resqnet \
  --source . \
  --region asia-south1 \
  --min-instances 0 --max-instances 2 --cpu 1 --memory 512Mi \
  --set-env-vars "APP_ENV=production,PERSISTENCE_BACKEND=auto,GCP_PROJECT_ID=<PROJECT_ID>,GCP_LOCATION=asia-south1,VERTEX_AI_ENABLED=true,CLOUD_LOGGING_ENABLED=true,CLOUD_TRANSLATION_ENABLED=true,AUTH_REQUIRED=true,ALLOW_DEV_ROLE_HEADERS=false" \
  --set-secrets "PUBSUB_VERIFICATION_TOKEN=PUBSUB_VERIFICATION_TOKEN:latest"
```
*(In this verification workstation, `gcloud`, `firebase`, and Colima Docker daemon were unavailable locally; Docker image execution and live Cloud Run URL health checks remain pending external cloud credentials.)*

---

## Troubleshooting

| Symptom | Likely Cause & Resolution |
|---|---|
| Frontend receives `HTTP 403` on approve/create | Active role (`Operator RBAC Role` or `X-Dev-Role`) lacks permission (`responder`/`warehouse_operator` cannot approve or create incidents). Switch to `controller` or `admin`. |
| Weather/Routing returns fallback (`is_live=false`) | Public API offline or rate-limited (`>8.0s` timeout). App safely degrades to stale cache / Haversine `1.32x`; retry via `Refresh Weather` once network recovers. |
| `413 Payload Too Large` or `415 Unsupported Media Type` on upload | File exceeds 5 MiB (`storage_service.py`), request exceeds `MAX_REQUEST_BODY_BYTES`, or file MIME type is outside `{pdf, txt, md, json, csv, png, jpg}`. |
| Gemini briefing shows `deterministic-template` | Neither `VERTEX_AI_ENABLED=true` (+ ADC/`GCP_PROJECT_ID`) nor `GEMINI_API_KEY` is configured, or model timed out (`>8.0s`). Expected safe fallback. |
| Cloud Run state resets after idle scale-to-zero | `GCP_PROJECT_ID` (Firestore) or managed `DATABASE_URL` (Cloud SQL) was omitted, causing container-local SQLite to reset on recycle. |

---

## Data Sources, Assumptions & Limitations

Mandatory disclosures live in [docs/DATA_AND_LIMITATIONS.md](docs/DATA_AND_LIMITATIONS.md). Key boundaries:
- **Live Public APIs**: Open-Meteo Forecast/Geocoding, OSM Nominatim, OSRM Public Demo (`is_estimated=true`), NASA EONET v3.
- **Explicitly Simulated**: Sample scenarios (`vijayawada-flood`, `himachal-cyclone`, `manila-typhoon`), breakdown toggles, road closure circles, and `IN_TRANSIT` vehicle midpoints (`is_simulated=true`).
- **Decision-Support Disclaimer**: Ripple-Rescue is a prototype coordination system; it does not replace official emergency agencies, verify live road passability, or guarantee medical/humanitarian outcomes without independent human verification.

---

## Performance & Reliability

Measured locally via `TestClient` against FastAPI + built `frontend/dist` (`PROMPTWARS_EVALUATION.md`):
- **Concurrency & Caching**: Parallel `asyncio.gather` across weather coordinates and `AGT-04`/`AGT-05`/`AGT-06`, TTL caches (`300s` weather/EONET, `3600s` geocode), `1.05s` public API spacing, and `React.lazy` route chunking.
- **Measured Local Latencies**: `GET /` `4.13 ms`; `GET /api/health` `1.21 ms`; `GET /api/gcp/status` `1.19 ms`; `GET /api/audit-logs?limit=5&offset=0` `1.04 ms`; `GET /api/mcp/tools` `0.93 ms`; `POST /api/translate` `2.13 ms`; cold initial offline `/api/dashboard` `5,309.33 ms` (fallback path).

---

## Future Development

1. Self-hosted OSRM / Valhalla instance for high-throughput multi-incident routing without shared public demo rate limits.
2. Live hardware GPS telemetry ingestion mapped via Cloud Pub/Sub -> Firestore real-time listeners.
3. Optional global Mixed-Integer Linear Programming (MILP) solver supporting multi-stop split vehicle routes.
4. Persistent Firestore-backed index for `DocumentStorageService` metadata and distributed Cloud Memorystore / Firestore Pub/Sub idempotency ledger.
5. Automated Playwright browser E2E suite in CI paired with live Firebase Emulator Suite verification.

---

## Contributing

1. Fork the repository and branch from `main` (keep final submission repository consolidated cleanly on `main`).
2. Never commit `.env`, API keys, SQLite databases, or `node_modules/`.
3. Run `./scripts/quality.sh` and confirm 0 lint, type, build, or test failures before opening a pull request; update `QA_REPORT.md` and `docs/` for any interface changes.

---

## Project Status

Core multi-location application, 9-agent concurrent orchestrator, deterministic optimiser, FastAPI RBAC backend, React/Leaflet frontend, all 8 Google Cloud SDK adapters (with tested fallbacks), `firestore.rules`, and 56 automated tests are implemented and passing locally. Live Cloud Run deployment, Firebase rules deployment, Docker image build verification, and live credentialed GCP execution remain pending an external GCP project with billing and CLI access.

---

## Acknowledgements & References

Built with [FastAPI](https://fastapi.tiangolo.com/), [React](https://react.dev/), [Leaflet](https://leafletjs.org/), [OpenStreetMap](https://www.openstreetmap.org/copyright), [Open-Meteo](https://open-meteo.com/), [OSRM](https://project-osrm.org/), [NASA EONET](https://eonet.gsfc.nasa.gov/), and [Google Cloud](https://cloud.google.com/) SDKs (`google-genai`, Firestore, Cloud Storage, Cloud Translation, Cloud Logging, Cloud Pub/Sub, Firebase Admin). Google Antigravity assisted with iterative architecture refinement, code auditing, accessibility checks, and multi-stage verification tooling.

---

## License

No `LICENSE` file is currently specified in this repository. Add an explicit open-source license file (such as Apache 2.0 or MIT) at the repository root prior to public distribution if desired.
