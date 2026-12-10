# GOOGLE_SERVICES.md — Google Cloud Integration Architecture & Honest Status Matrix

This document details every Google Cloud integration implemented in **Ripple-Rescue**, following strict verification standards: no live cloud execution is claimed where GCP credentials or CLIs were absent in the local environment. All adapters use official Google Cloud Python SDKs and are verified locally through automated boundary and API integration tests plus deterministic fallbacks.

---

## 1. Environment & Credential Status Observed

| Tool / Credential Check | Observed State | Impact |
|---|---|---|
| `gcloud` CLI | Not installed on host | Live Cloud Run deploy (`gcloud run deploy`) not executed from this host |
| `firebase` CLI | Not installed on host | Live Firebase rule deploy (`firebase deploy`) not executed from this host |
| Application Default Credentials (`ADC`) | Absent (`ENV_KEYS: []`) | Live GCP project calls degrade safely to local persistence / deterministic fallbacks |
| Official Python SDKs (`requirements.txt`) | Installed in `.venv` | `google-genai`, `google-cloud-firestore`, `google-cloud-storage`, `google-cloud-logging`, `google-cloud-translate`, `google-cloud-pubsub`, `firebase-admin` |

---

## 2. Service-by-Service Integration Matrix

| # | Google Cloud Service | Local Verification Status | Adapter / Config Location | Fallback Behavior |
|---|---|---|---|---|
| 1 | **Vertex AI — Gemini** | SDK adapter + schema/timeout/fallback tests passing | `backend/app/gcp/vertex_gemini.py`, `backend/app/agents/monitoring_agent.py` | Deterministic operational briefing & notice template |
| 2 | **Cloud Firestore** | SDK repo + batch + atomic `@transactional` + `firestore.rules` + `firestore.indexes.json` verified with boundary fakes | `backend/app/gcp/firestore_repo.py`, `backend/app/db/repository.py`, `firestore.rules`, `firestore.indexes.json` | Automatic fallback to SQLAlchemy (`sqlite-persistent-local` or `postgresql-persistent`) |
| 3 | **Cloud Storage (GCS)** | Upload MIME/size/traversal validation + local vault roundtrip + mocked GCS V4 signed URL verified | `backend/app/gcp/storage_service.py`, `backend/app/api/routes.py` (`/api/documents*`) | Private local vault (`./data/documents`) proxied via authenticated backend download |
| 4 | **Cloud Logging** | Structured JSON formatter, `request_id`/`incident_id`/`agent_execution_id` correlation, & secret redaction verified live | `backend/app/gcp/cloud_logging.py`, `backend/app/main.py` | Structured stdout JSON logs captured natively by Cloud Run log agent |
| 5 | **Cloud Run** | Multi-stage `Dockerfile`, `$PORT` binding, `/api/health`, non-root user, FastAPI SPA static serving verified via TestClient | `Dockerfile`, `backend/app/main.py` | Local `.venv/bin/uvicorn` execution |
| 6 | **Cloud Translation** | EN/TE/HI token-preserving wrapper + mocked `translate_text` v3 client + API failure fallback verified | `backend/app/gcp/translation_service.py`, `frontend/src/screens/DeliveryPlanningScreen.tsx` | Offline token-preserving EN/TE/HI glossary with mandatory human-review notice |
| 7 | **Firebase Authentication & RBAC** | `firebase_admin.auth.verify_id_token` boundary check, 401 expiry rejection, & 4-role backend RBAC (`403`) verified | `backend/app/gcp/firebase_auth.py`, `firestore.rules`, `frontend/src/App.tsx` | Controlled dev-mode `X-Dev-Role` fallback when `AUTH_REQUIRED=false` |
| 8 | **Cloud Pub/Sub** | Event publisher hook in `EventBus`, push webhook (`POST /api/events/pubsub`), dedup, & DLQ verified | `backend/app/gcp/pubsub_service.py`, `backend/app/services/event_bus.py` | In-process `EventBus` + WebSocket (`/api/ws`) event delivery + in-memory DLQ inspection |

---

## 3. Detailed Service Documentation

### A. Vertex AI — Gemini (`backend/app/gcp/vertex_gemini.py`)
- **Workflow Supported**: `AGT-09` (`MonitoringVerificationAgent`) executive briefing summarisation (`OperationalBriefing`), and structured relief dispatch drafting (`POST /api/briefing/draft-notice`) in `DeliveryPlanningScreen`.
- **Implementation**: `VertexGeminiClient` supports `vertexai=True` (via `VERTEX_AI_ENABLED=true`, `GCP_PROJECT_ID`, `GCP_LOCATION`) or `gemini-api-key` (`GEMINI_API_KEY`). Uses `response_mime_type="application/json"`, validates responses strictly against Pydantic `StructuredBriefingPayload` and `StructuredMultilingualNotice`, enforces an `8.0s` timeout (`asyncio.wait_for`) and 2 bounded attempts, and never supplies stock, routes, or quantities.
- **Permissions Required**: `roles/aiplatform.user` on Cloud Run runtime service account.
- **Automated Tests**: `test_vertex_gemini_mode_selection`, `test_vertex_gemini_structured_briefing_and_timeout_fallback`, `test_vertex_gemini_draft_relief_instruction_preserves_deterministic_fallback`.

### B. Cloud Firestore (`backend/app/gcp/firestore_repo.py`, `firestore.rules`, `firestore.indexes.json`)
- **Workflow Supported**: Persistent storage across Cloud Run revisions for `incidents`, `affected_communities`, `warehouses`, `vehicles`, `hazards`, `deliveries`, `agent_runs`, `audit_logs`, and `app_settings`.
- **Implementation**: `FirestoreRepository` implements `PersistenceRepository` (`backend/app/db/repository.py`). `_select_repository` in `backend/app/services/state_store.py` selects Firestore automatically when `PERSISTENCE_BACKEND=firestore` or `PERSISTENCE_BACKEND=auto` + `GCP_PROJECT_ID` is set, falling back safely to `DatabaseRepository` on missing ADC. `atomic_reserve_delivery` executes inside `@firestore.transactional` to guard delivery approval, warehouse stock reservation, and vehicle assignment atomically. `firestore.rules` enforces custom-claim RBAC, strict schema types, immutable IDs, and backend-only `audit_logs`/`agent_runs`.
- **Permissions Required**: `roles/datastore.user`.
- **Automated Tests**: `test_firestore_repository_roundtrip_and_pagination`, `test_firestore_atomic_reserve_delivery_prevents_double_approval`, `test_repository_auto_selection_falls_back_on_firestore_init_error`.

### C. Cloud Storage (`backend/app/gcp/storage_service.py`)
- **Workflow Supported**: Uploading and retrieving supporting incident evidence/reports (`POST /api/documents`, `GET /api/documents`, `GET /api/documents/{id}/download`) in `LiveIncidentsScreen`.
- **Implementation**: `DocumentStorageService` enforces `MAX_UPLOAD_BYTES = 5 MiB`, strict MIME allowlist (`pdf`, `txt`, `md`, `json`, `csv`, `png`, `jpeg`), path-traversal sanitization (`SAFE_FILENAME_RE`), private object upload (`google.cloud.storage`), and time-limited V4 `generate_signed_url`.
- **Permissions Required**: `roles/storage.objectAdmin` + `roles/iam.serviceAccountTokenCreator` (for V4 signed URLs on Cloud Run).
- **Automated Tests**: `test_cloud_storage_validation_and_local_vault`, `test_cloud_storage_gcs_mock_signed_url`.

### D. Cloud Logging (`backend/app/gcp/cloud_logging.py`)
- **Workflow Supported**: Request and pipeline observability across FastAPI middleware (`X-Request-ID`), `EmergencyOrchestrator` (`incident_id`), and `execute_agent_step` (`agent_execution_id`).
- **Implementation**: `StructuredJsonFormatter` injects `ContextVar` correlation IDs and `sanitize_log_fields` redacts secret keys (`api_key`, `token`, `authorization`, `password`, `secret`). Uses `google.cloud.logging` when `CLOUD_LOGGING_ENABLED=true`.
- **Permissions Required**: `roles/logging.logWriter`.
- **Automated Tests**: `test_cloud_logging_redacts_secrets_and_correlates_context`.

### E. Cloud Run (`Dockerfile`)
- **Workflow Supported**: Single lightweight multi-stage container packaging built React SPA (`frontend/dist`) + FastAPI API serving `/api/*` and SPA fallback, listening on `0.0.0.0:${PORT:-8080}`.
- **Deploy Command** (for authenticated `gcloud` environment in `asia-south1`):
  ```bash
  gcloud run deploy resqnet \
    --source . \
    --region asia-south1 \
    --min-instances 0 \
    --max-instances 2 \
    --cpu 1 \
    --memory 512Mi \
    --set-env-vars "APP_ENV=production,PERSISTENCE_BACKEND=auto,GCP_LOCATION=asia-south1,VERTEX_AI_ENABLED=true,CLOUD_LOGGING_ENABLED=true,CLOUD_TRANSLATION_ENABLED=true,AUTH_REQUIRED=true"
  ```

### F. Cloud Translation (`backend/app/gcp/translation_service.py`)
- **Workflow Supported**: Operator translation of emergency dispatch notifications into **English (`en`)**, **Telugu (`te`)**, and **Hindi (`hi`)** via `POST /api/translate` and `DeliveryPlanningScreen`.
- **Implementation**: Protects numeric quantities, coordinates, and entity IDs (`_protect_tokens` / `_restore_tokens`) around `google.cloud.translate_v3.TranslationServiceClient.translate_text`. Every output includes `numbers_preserved_intact`, `requires_human_review=True`, and an explicit verification notice before field dispatch.
- **Permissions Required**: `roles/cloudtranslate.user`.
- **Automated Tests**: `test_cloud_translation_en_te_hi_preserves_numbers_and_review_flag`, `test_cloud_translation_api_mock_protects_tokens_and_handles_failure`, `test_translation_protect_and_restore_preserves_coordinates_and_ids`.

### G. Firebase Authentication & RBAC (`backend/app/gcp/firebase_auth.py`)
- **Workflow Supported**: Identity resolution (`GET /api/auth/me`) and backend-enforced RBAC across all API mutations and scoped MCP tools:
  - `admin`
  - `controller` (incidents, communities, hazards, simulation triggers, delivery approval/rejection)
  - `warehouse_operator` (warehouse creation, stock updates, vehicle registration)
  - `responder` (milestone updates `DISPATCHED` -> `IN_TRANSIT` -> `DELIVERED` / `FAILED`, evidence upload, translation)
- **Implementation**: Verifies Firebase ID JWT via `firebase_admin.auth.verify_id_token` custom claims (`role`). When `AUTH_REQUIRED=false` in local dev/testing, `X-Dev-Role` allows operators/reviewers to test real backend `403 Forbidden` enforcement interactively.
- **Automated Tests**: `test_auth_required_rejects_missing_and_invalid_tokens`, `test_firebase_bearer_token_verified_and_expired_rejected`, `test_rbac_backend_enforced_across_roles`.

### H. Cloud Pub/Sub (`backend/app/gcp/pubsub_service.py`)
- **Workflow Supported**: Asynchronous domain event publishing from `EventBus` and push webhook ingestion (`POST /api/events/pubsub`).
- **Implementation**: Validates push verification tokens (`PUBSUB_VERIFICATION_TOKEN`), parses base64-encoded `PubSubEventPayload`, deduplicates repeated `messageId`/`event_id` deliveries idempotently, and routes malformed payloads to DLQ tracking (`PUBSUB_DLQ_TOPIC_ID` + `get_dlq_records()`).
- **Permissions Required**: `roles/pubsub.publisher` (and OIDC/token push subscription configuration).
- **Automated Tests**: `test_pubsub_publish_dedup_and_dlq`, `test_pubsub_missing_message_id_routes_to_dlq`, `test_gcp_endpoints_status_translate_documents_and_pubsub`.
