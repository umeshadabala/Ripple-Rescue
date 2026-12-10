# Data Sources, Assumptions, and Limitations — Ripple-Rescue

> **Responsible-Use Advisory**: Ripple-Rescue is an emergency logistics decision-support and training prototype. Operational plans, routes, forecasts, and machine-translated notices require human authorisation and independent local safety verification before any real-world dispatch or life-safety communication.

---

## 1. Classification of Every Data Source

| Category | Source / Storage | Data Classification | Notes |
|---|---|---|---|
| Weather observations | Open-Meteo Forecast API | Live Public API (cached `300s`) | Labelled `Forecast observation only`; retains stale cache (`is_stale=true`) or `deterministic-fallback` (`is_live=false`) if offline |
| Global place coordinates | Open-Meteo Geocoding + OSM Nominatim | Live Public API (cached `3600s`) | Rate-limited (`>=1.05s`) with explicit error reporting on outage |
| Global disaster alerts | NASA EONET v3 (`status=open`) | Live Public API (cached `300s`) | Displays `connected=false` honestly if unreachable; never invents events |
| Road corridors & ETAs | OSRM Public Demo + OSM map tiles | Estimated Routing (`is_estimated=true`) | Does not verify live traffic, flooding depth, bridge load limits, or police checkpoints; falls back to Haversine `1.32x` detour estimation if OSRM is unavailable |
| Default regional scenarios | `backend/app/services/scenario_data.py` | **Explicitly Simulated** (`is_simulated=true`, `data_source="scenario-sample"`) | Covers Vijayawada (India), Himachal Pradesh (India), and Metro Manila (Philippines) |
| Operator-created records | User input via UI / API | Manual Operator Entry (`data_source="manual-entry"`) | Persisted in active repository (Firestore or SQLAlchemy DB) |
| Vehicle map locations | State transitions (`state_store.py`) | **Simulated Position / Depot Standby** | Ripple-Rescue has **no live GPS hardware feed** (`tracking_mode="depot-standby"` or `"simulated-position"`) |
| Briefings & translations | Vertex AI / Gemini + Cloud Translation | AI / MT Advisory | Strict Pydantic outputs + mandatory `requires_human_review=true` |

---

## 2. Key Technical & Operational Limitations

1. **No Live Field Dispatch or GPS Telemetry**: Approving/advancing deliveries updates internal state transitions and inventory ledgers only; no external emergency agency APIs or GPS trackers are connected.
2. **Heuristic Optimiser Scope**: The constrained optimiser runs greedy priority passes (`O(C * V)`) for sub-millisecond UI responsiveness rather than global Mixed-Integer Linear Programming; trucks cannot currently execute multi-stop split deliveries in one trip.
3. **Public Demo API Limits**: Public OSRM (`router.project-osrm.org`), Nominatim, and Open-Meteo APIs are shared best-effort endpoints; production workloads require self-hosted OSRM/Valhalla instances or commercial SLAs.
4. **Cloud Persistence vs. Local Container Disk**: Cloud Run instances use ephemeral container filesystems. Leaving `DATABASE_URL=sqlite:///./ripple_rescue.db` without `GCP_PROJECT_ID` (Firestore) or Cloud SQL will lose data on container recycle.
5. **In-Memory Document Index & Pub/Sub Dedup Cache**: `DocumentStorageService._records` and `CloudPubSubService._processed_ids` currently reside per-instance in memory unless extended to Firestore collection indexing.
6. **Current Host Environment Limits**: `gcloud`, `firebase` CLI, ADC credentials, active Colima Docker daemon, and Playwright were unavailable on the verification workstation; see [QA_REPORT.md](../QA_REPORT.md) and [GOOGLE_SERVICES.md](../GOOGLE_SERVICES.md) for exact boundaries.
