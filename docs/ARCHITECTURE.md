# System Architecture — Ripple-Rescue

This document details the subsystem architecture, persistence abstractions, concurrency model, and real-time event pipeline implemented in Ripple-Rescue.

---

## 1. High-Level Topology

```mermaid
flowchart TB
    subgraph Browser["Frontend SPA (React 18 + Vite 6 + Tailwind CSS v4 + Leaflet)"]
        UI["6 Lazy-Loaded Operational Screens"]
        WSClient["useRealtimeEvents WebSocket Client (/api/ws)"]
        APIClient["apiClient (AbortController + X-Dev-Role / Bearer Auth)"]
    end

    subgraph FastAPI["Backend Service (Python 3.12 + FastAPI 0.115)"]
        MW["SecurityHeaders + RequestID + MaxBodySize Middleware (main.py)"]
        Router["REST & WS Router (/api/*) + RBAC require_roles"]
        MCP["RippleRescueMCPServer (/api/mcp/tools, /api/mcp/invoke)"]
        Store["SimulationStateStore (asyncio.Lock guarded)"]
        EB["EventBus (Sequenced History + External Sink)"]
        ORCH["EmergencyOrchestrator (9 Specialist Agents)"]
    end

    subgraph Providers["External Data Providers"]
        OM["OpenMeteoWeatherProvider"]
        GEO["CompositeGeocodingProvider (Open-Meteo + Nominatim)"]
        OSRM["OSRMRoutingProvider (lon,lat + 1.05s Spacing + Detour Fallback)"]
        EONET["NasaEonetFeedProvider (EONET v3)"]
    end

    subgraph GCP["Google Cloud Services (backend/app/gcp/)"]
        VAI["VertexGeminiClient"]
        FS["FirestoreRepository + firestore.rules"]
        GCS["DocumentStorageService"]
        GTR["CloudTranslationService (EN/TE/HI)"]
        FBA["FirebaseAuthVerifier"]
        CLOG["StructuredJsonFormatter / Cloud Logging"]
        PS["CloudPubSubService (Push Webhook + DLQ)"]
    end

    SQL["DatabaseRepository (SQLAlchemy: SQLite / PostgreSQL)"]

    APIClient --> MW --> Router
    WSClient <--> Router
    Router --> Store
    Router --> MCP
    Router --> GCS & GTR & FBA & PS
    Store --> EB --> PS
    Store --> ORCH
    ORCH --> Providers
    ORCH --> VAI
    Store --> FS
    Store --> SQL
    MW --> CLOG
```

---

## 2. Subsystem Responsibilities

### Frontend Application (`frontend/`)
- **Entry & Shell (`frontend/src/App.tsx`)**: Manages global navigation across six lazy-loaded screens via `React.lazy` + `Suspense`, region switching, operator RBAC header selection (`X-Dev-Role`), WebSocket synchronization, and `AbortController` dashboard fetch cancellation.
- **Map Component (`frontend/src/components/TacticalMap.tsx`)**: Renders OpenStreetMap tiles via `react-leaflet` for incidents, communities, warehouses, vehicle coordinates (labelled `simulated-position` or `depot-standby`), OSRM road route polylines, circular simulated road closures, NASA EONET markers, layer toggles, and an accessible textual summary/table toggle.
- **Production Bundle Splitting (`frontend/vite.config.ts`)**: Splits `react-vendor`, `leaflet`, `lucide`, and screen chunks (`manualChunks(id)`), compiled to `frontend/dist/` and served statically by FastAPI in production.

### Backend Application (`backend/app/`)
- **Middleware (`backend/app/main.py`)**: Assigns/propagates `X-Request-ID` (`ContextVar` correlation), logs request completion/duration, enforces `MAX_REQUEST_BODY_BYTES` (HTTP `413`), configures restricted `CORS_ORIGINS`, and injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
- **State Store (`backend/app/services/state_store.py`)**: Single-instance concurrency is protected via `asyncio.Lock()`. Mutations persist atomically via the active `PersistenceRepository` and broadcast typed events via `EventBus`.
- **Persistence Abstraction (`backend/app/db/repository.py`)**: `_select_repository()` picks `FirestoreRepository` when `PERSISTENCE_BACKEND=firestore` or when `PERSISTENCE_BACKEND=auto` and `GCP_PROJECT_ID` resolves with credentials; otherwise falls back cleanly to `DatabaseRepository` (`sqlite:///./ripple_rescue.db` locally or `DATABASE_URL` PostgreSQL in production) with tracked migrations (`backend/app/db/migrations.py`).
- **Scoped MCP Dispatcher (`backend/app/mcp_server.py`)**: Exposes four role-restricted tools (`get_incident_summary`, `check_warehouse_stock`, `evaluate_route_corridor`, `translate_relief_notice`) with JSON Schema inputs and zero raw database write access.
