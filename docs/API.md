# API Reference — Ripple-Rescue

All HTTP routes are mounted under unversioned `/api` (FastAPI OpenAPI metadata `version="2.0.0"`). Request/response models are validated with Pydantic v2 in `backend/app/models/api.py` and `backend/app/models/domain.py`.

---

## 1. Authentication & Rate Limiting Overview

- **RBAC Enforcement**: Controlled by `AUTH_REQUIRED` and `ALLOW_DEV_ROLE_HEADERS`.
  - When `AUTH_REQUIRED=true`: callers must send `Authorization: Bearer <Firebase ID Token>`. Missing or invalid/expired tokens return `HTTP 401`.
  - When `AUTH_REQUIRED=false` and `ALLOW_DEV_ROLE_HEADERS=true`: `X-Dev-Role` (`admin`, `controller`, `warehouse_operator`, `responder`; defaults to `controller`) and `X-Dev-Actor` identify caller permissions. Invalid roles return `400`; insufficient permissions return `403`.
- **Rate Limiting**: `SlidingWindowRateLimiter` allows `30 requests / 60s` per client IP on compute/mutation-heavy endpoints (`HTTP 429` when exceeded).
- **Body Size Limit**: `MAX_REQUEST_BODY_BYTES` defaults to `6291456` (6 MiB); larger requests return `HTTP 413`.

---

## 2. System, Auth & Google Cloud Status

| Method & Route | Auth / Role | Purpose & Response |
|---|---|---|
| `GET /api/health` | Public | Returns `{status, service, version, gemini_configured, database_backend, active_scenario_id, simulation_tick, persistence_notice}` |
| `GET /api/auth/me` | Any authenticated role | Returns `{uid, email, role, auth_source, auth_required, allow_dev_role_headers}` |
| `GET /api/gcp/status` | Any authenticated role | Returns `GCPStatusResponse` with honest status (`configured`, `fallback-active`, `local-structured-json`, `enforced`, `ready-config`) across all 8 GCP services |

Example:
```bash
curl -s http://127.0.0.1:8080/api/health
```

---

## 3. Multi-Location Geocoding, Scenarios & Operational State

| Method & Route | Role Required | Inputs / Query / Body | Response Schema |
|---|---|---|---|
| `GET /api/geocode` | Any role | `?q=<string 2..120>&limit=<1..10>` | `GeocodeSearchResponse` (`results`, `error`) |
| `GET /api/scenarios` | Any role | — | `List[ScenarioSummary]` |
| `POST /api/scenarios/switch` | `admin`, `controller` (rate-limited) | `{"scenario_id": "himachal-cyclone"}` | `DashboardResponse` |
| `GET /api/dashboard` | Any role | — | `DashboardResponse` |
| `GET /api/incidents` | Any role | — | `IncidentsResponse` |
| `POST /api/incidents` | `admin`, `controller` (rate-limited) | `CreateIncidentRequest` (`title`, `incident_type`, `location_name`, `region`, `country`, `coordinates`, `severity_score` 0.05..1.0, `affected_population`, `notes`) | `DashboardResponse` |
| `PATCH /api/incidents/{incident_id}` | `admin`, `controller` | `UpdateIncidentRequest` (`severity_score?`, `affected_population?`, `status?`) | `DashboardResponse` (`404` if missing) |
| `POST /api/communities` | `admin`, `controller` (rate-limited) | `CreateCommunityRequest` (`incident_id`, `name`, `district`, `coordinates`, `population`, `severity_score`, `vulnerability_index`) | `DashboardResponse` (`404` if incident missing) |

---

## 4. Inventory, Fleet, Weather, Routes & Simulation

| Method & Route | Role Required | Inputs / Body | Response & Errors |
|---|---|---|---|
| `GET /api/inventory` | Any role | — | `InventoryResponse` |
| `POST /api/warehouses` | `admin`, `controller`, `warehouse_operator` (rate-limited) | `CreateWarehouseRequest` | `DashboardResponse` |
| `PUT /api/warehouses/{warehouse_id}/stock` | `admin`, `controller`, `warehouse_operator` | `UpdateWarehouseStockRequest` (`water_liters`, `food_packs`, `medical_kits`) | `DashboardResponse` (`404` if missing) |
| `GET /api/fleet` | Any role | — | `FleetResponse` |
| `POST /api/vehicles` | `admin`, `controller`, `warehouse_operator` (rate-limited) | `CreateVehicleRequest` | `DashboardResponse` (`404` if depot missing) |
| `GET /api/weather` | Any role | `?refresh=true\|false` | `WeatherResponse` |
| `GET /api/routes` | Any role | — | `RoutesResponse` (`routes`, `hazards`) |
| `GET /api/agents` | Any role | — | `AgentsResponse` (`agents`, `timeline`, `run_history`, `briefing`) |
| `POST /api/simulation/run` | `admin`, `controller` (rate-limited) | `SimulationRunRequest` (`weights?`, `refresh_weather`, `triggered_by`) | `DashboardResponse` |
| `POST /api/simulation/scenario` | `admin`, `controller` (rate-limited) | `ScenarioUpdateRequest` (`action`: `toggle_road_closure` \| `add_road_closure` \| `toggle_vehicle_breakdown` \| `update_weights`) | `DashboardResponse` (`400`, `404`, `409`) |
| `POST /api/simulation/reset` | `admin`, `controller` (rate-limited) | — | `DashboardResponse` |

---

## 5. Deliveries, Documents, Translation, Audit Logs, Pub/Sub & MCP

| Method & Route | Role Required | Inputs / Body | Response & Errors |
|---|---|---|---|
| `GET /api/deliveries` | Any role | — | `DeliveriesResponse` |
| `POST /api/deliveries/{delivery_id}/approve` | `admin`, `controller` | `DeliveryDecisionRequest` (`reason?`, `actor`) | `DeliveryProposal` (`404`, `409` on double approval / stock or vehicle conflict) |
| `POST /api/deliveries/{delivery_id}/reject` | `admin`, `controller` | `DeliveryDecisionRequest` (`reason?`, `actor`) | `DeliveryProposal` (`404`, `409`) |
| `POST /api/deliveries/{delivery_id}/status` | `admin`, `controller`, `responder` | `DeliveryStatusUpdateRequest` (`status`, `note?`, `actor`) | `DeliveryProposal` (`404`, `409` on invalid transition) |
| `POST /api/translate` | Any role | `{"text": "...", "target_language": "te", "source_language": "en"}` | `TranslateResponse` (`en`, `te`, `hi`; returns `requires_human_review=true`) |
| `POST /api/briefing/draft-notice` | `admin`, `controller` | `{"community_name": "...", "supplies_summary": "...", "eta_minutes": 20}` | `DraftNoticeResponse` |
| `GET /api/documents` | Any role | `?incident_id=<optional>` | `DocumentsListResponse` |
| `POST /api/documents` | `admin`, `controller`, `responder` | Multipart form: `incident_id`, `file` | `IncidentDocumentRecord` (`400` empty, `413` >5 MiB, `415` bad MIME) |
| `GET /api/documents/{document_id}/download` | Any role | Path `document_id` | Raw file download (`404` if missing) |
| `GET /api/audit-logs` | Any role | `?limit=20&offset=0` | `AuditLogsPageResponse` |
| `GET /api/events/history` | Any role | — | `EventsHistoryResponse` |
| `POST /api/events/pubsub` | Webhook token (`?token=...` if configured) | `PubSubPushEnvelope` | `PubSubProcessResult` (`401` token mismatch, `400` malformed -> DLQ) |
| `GET /api/mcp/tools` | Caller role filtered | — | `List[MCPToolDefinition]` |
| `POST /api/mcp/invoke` | Scoped per tool | `{"tool_name": "...", "arguments": {...}}` | `MCPToolInvocationResponse` (`403` forbidden, `404` unknown) |

---

## 6. WebSocket Interface (`/api/ws`)

- Sends initial `connection.established` frame (`sequence: 0`) on connect.
- Streams sequenced `RealtimeEvent` JSON frames (`event_id`, `sequence`, `event_type`, `timestamp`, `payload`).
- Emits `heartbeat` frames every `15.0s` while idle.
