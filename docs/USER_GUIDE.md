# User & Operator Guide — Ripple-Rescue

This guide walks operators and evaluators through every screen and interactive workflow in the Ripple-Rescue UI.

---

## 1. Global Header & Navigation Controls (`App.tsx`)

- **Sidebar Navigation**: Switch between the 6 operational workspaces:
  1. `Command Centre`
  2. `Live Incidents`
  3. `Resource Inventory`
  4. `Fleet Operations`
  5. `Delivery Planning`
  6. `AI Agent Network`
- **Role Selector (`Operator RBAC Role`)**: Selects `controller`, `admin`, `warehouse_operator`, or `responder` (sent as `X-Dev-Role` in dev mode) so evaluators can test real backend `403 Forbidden` enforcement directly.
- **Operational Region Selector**: Switch immediately between `vijayawada-flood`, `himachal-cyclone`, and `manila-typhoon` without restarting the server.
- **Top Actions**: `Refresh Weather` (bypasses `300s` Open-Meteo cache), `Reset Scenario` (restores regional baseline), and `Run 9-Agent Pipeline`.
- **WebSocket Indicator**: Sidebar displays `CONNECTED` / `RECONNECTING` / `OFFLINE`, active tick, pipeline duration (`ms`), and persistence backend (`DB: ...`).

---

## 2. Screen-by-Screen Workflows

### Screen 1: Command Centre (`CommandCentreScreen.tsx`)
- Displays 5 KPI cards (`Active Incidents`, `Affected Population`, `Supply Shortages`, `Available Vehicles`, and delivery progress).
- Interactive Leaflet/OpenStreetMap `TacticalMap`: toggle map layers (`Incidents`, `Communities`, `Warehouses`, `Vehicles`, `Routes`, `Closures`, `EONET`), or switch to **Textual Summary** view for keyboard/screen-reader table access.
- Quick `Approve` / `Reject` / status advancement buttons on active proposals, plus Optimised vs. Nearest-Warehouse Baseline metrics and critical alerts.

### Screen 2: Live Incidents (`LiveIncidentsScreen.tsx`)
- **Search & Create Incident**: Use the Open-Meteo / Nominatim geocoder (`Search Any Global City`) to autofill coordinates, adjust hazard type, severity (`0.05–1.0`), and population, and click create (`POST /api/incidents`). Validates required fields inline.
- **Add Affected Community**: Attach new sectors to any active incident (`POST /api/communities`).
- **Update Priority Weights**: Adjust `Severity`, `Vulnerability`, `Population`, and `Deficit` scoring weights and recalculate priority scores (`0–100`).
- **Incident Reports & Evidence Vault (Cloud Storage)**: Select an incident and upload `.txt`, `.csv`, `.json`, `.pdf`, `.png`, or `.jpg` reports (max `5 MiB`) via `POST /api/documents` and download stored files.

### Screen 3: Resource Inventory (`ResourceInventoryScreen.tsx`)
- Inspect per-category water, food, and medical supply balances (`Available`, `Reserved`, `Dispatched`, `Deficit`).
- **Add Warehouse**: Geocode any global location and initialize opening depot stock (`POST /api/warehouses`).
- **Adjust Stock**: Edit available warehouse quantities inline (`PUT /api/warehouses/{id}/stock`) — requires `warehouse_operator`, `controller`, or `admin`.

### Screen 4: Fleet Operations (`FleetOperationsScreen.tsx`)
- View fleet readiness summary (`Available`, `Assigned / En-Route`, `Unavailable / Breakdown`).
- **Register Vehicle**: Add a truck/tanker/van (`>= 50 kg`) anchored to an existing warehouse (`POST /api/vehicles`).
- **Simulate Breakdown**: Toggle a vehicle between `AVAILABLE` and `UNAVAILABLE` (`toggle_vehicle_breakdown`) and inspect automatic allocator recalculation.

### Screen 5: Delivery Planning (`DeliveryPlanningScreen.tsx`)
- **Simulated Road Closures**: Toggle existing closures or place new custom radius closures (`add_road_closure`) and click `Recalculate Allocation`.
- **Paginated Proposals Table & Inspector**: Filter by status, paginate (`5` per page), inspect cargo, rationale, and milestone timeline, click `Approve & Reserve Stock` or `Reject`, then advance lifecycle stages (`DISPATCHED -> IN_TRANSIT -> DELIVERED` or `Mark Failed`).
- **Multilingual Community Relief Notice**: Click `Draft & Translate Notice` to generate an English notice anchored to cargo quantities (`/api/briefing/draft-notice`) and translate into Telugu (`te`), Hindi (`hi`), or English (`en`) via `/api/translate`, then check the human verification box before field use.

### Screen 6: AI Agent Network (`AgentNetworkScreen.tsx`)
- Inspect the 9-stage pipeline timeline, individual agent execution cards (sources, confidence, duration, warnings/errors, explanations), Gemini/deterministic executive briefing, orchestrated run history, paginated audit log (`/api/audit-logs`), and the **Google Cloud Services Integration Status** panel (`/api/gcp/status`).
