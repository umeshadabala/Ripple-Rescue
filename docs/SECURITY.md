# Security Model & Hardening — Ripple-Rescue

---

## 1. Authentication & Backend-Enforced RBAC (`backend/app/gcp/firebase_auth.py`)

Authorization is enforced on FastAPI routes via `Depends(require_roles(...))` — frontend controls (`App.tsx`) never act as security boundaries.

| Role (`UserRole`) | Permitted Operations |
|---|---|
| `admin` | Full operational, scenario, warehouse, fleet, incident, delivery, document, translation, and MCP access |
| `controller` | Scenario switch, create/update incidents & communities, hazard/simulation controls, approve/reject proposals, draft briefing notices, upload evidence, advance deliveries |
| `warehouse_operator` | Register warehouses (`POST /api/warehouses`), adjust stock (`PUT /api/warehouses/{id}/stock`), register vehicles (`POST /api/vehicles`), inspect `check_warehouse_stock` MCP tool |
| `responder` | Read operational dashboards, advance authorized active deliveries (`DISPATCHED` -> `IN_TRANSIT` -> `DELIVERED` / `FAILED`), translate notices, upload supporting incident documents |

When `AUTH_REQUIRED=true`, callers must present a valid Firebase ID JWT (`Authorization: Bearer <token>`). Custom claims (`request.auth.token.role`) determine permissions. When `AUTH_REQUIRED=false` and `ALLOW_DEV_ROLE_HEADERS=true` (local development default), `X-Dev-Role` lets reviewers verify `403` enforcement interactively.

---

## 2. Firestore Security Rules (`firestore.rules`)

- Root default-deny: `match /{document=**} { allow read, write: if false; }`.
- Mandatory Firebase auth + valid role custom claim (`isAuthorizedStaff()`) on every collection.
- `incidents`, `affected_communities`, `warehouses`, `vehicles`, `hazards`, `deliveries`, `documents`, `app_settings` validate strict field presence, types, numeric ranges, coordinate bounds, and immutable creation IDs on both `create` and `update`.
- `warehouse_operator` updates are constrained strictly to `available_stock` (+ `updated_at`), protecting `reserved_stock` and `dispatched_stock` from non-admin mutation.
- `audit_logs` and `agent_runs` disallow all client writes (`allow create, update, delete: if false;`).

---

## 3. HTTP, Upload & MCP Protections

- **Headers & CORS (`main.py`)**: Configures restricted `CORS_ORIGINS` (`allow_credentials=False`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `X-Request-ID`.
- **Body Size & Rate Limiting**: Middleware rejects `Content-Length > MAX_REQUEST_BODY_BYTES` (`6 MiB`) with `HTTP 413`. Expensive mutation endpoints apply `SlidingWindowRateLimiter` (`30 req / 60s` per client IP -> `429`).
- **Upload Hardening (`storage_service.py`)**: Rejects empty files (`400`), files > `5 MiB` (`413`), and disallowed MIME types (`415`, allowlist: `.pdf`, `.txt`, `.md`, `.json`, `.csv`, `.png`, `.jpg`), strips path traversal segments (`..`) via regex, and generates short-lived V4 signed URLs on GCS.
- **Scoped MCP Tools (`mcp_server.py`)**: Exposes four read/translation tools strictly gated by caller role — zero raw database write or filesystem endpoints.
- **Secret & Log Hygiene**: `.gitignore` excludes `.env`, `*.pem`, `*.key`, `*.db*`, and `data/`. `sanitize_log_fields` redacts secret keys (`api_key`, `token`, `secret`, `password`, `authorization`). `scripts/quality.sh` checks tracked files for secret patterns.

---

## 4. Vulnerability Reporting

Do not open public issues containing exploit payloads or credentials. Remove any sensitive test artifacts locally (`rm -f .env *.db*`) and notify the repository maintainers privately through your organization's security contact channel.
