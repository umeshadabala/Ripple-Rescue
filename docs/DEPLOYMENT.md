# Deployment Guide — Docker & Google Cloud Run

Ripple-Rescue packages its compiled React/Vite frontend (`frontend/dist`) and FastAPI backend (`backend/app/main.py`) inside a single lightweight container image targeting Google Cloud Run (`asia-south1`, service `resqnet`).

---

## 1. Multi-Stage Dockerfile Architecture (`Dockerfile`)

1. **Stage 1 (`node:20-alpine`)**: Installs frontend dependencies (`npm ci --no-audit --no-fund`) and builds production assets (`npm run build`).
2. **Stage 2 (`python:3.12-slim`)**: Creates non-root user `appuser`, installs `requirements.txt` (`--no-cache-dir`), copies `backend/` and built `frontend/dist`, sets `PORT=8080`, and executes:
   ```sh
   uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8080}
   ```

---

## 2. Local Docker Execution

```bash
docker build -t ripple-rescue:local .
docker run --rm -p 8080:8080 \
  -e APP_ENV=production \
  -e CORS_ORIGINS="http://localhost:8080" \
  ripple-rescue:local

# Health check
curl -s http://127.0.0.1:8080/api/health
```

**Host Status Note**: In this sandbox environment, the local Colima Docker daemon was inactive, so `docker build` could not be executed locally. All single-server SPA serving (`/`) and `/api/health` responses were verified directly using FastAPI.

---

## 3. Google Cloud Run Production Deployment (`asia-south1`)

### Prerequisites
- Google Cloud project with active billing and `gcloud` CLI authenticated.
- Enabled APIs: `run.googleapis.com`, `cloudbuild.googleapis.com`, `aiplatform.googleapis.com`, `firestore.googleapis.com`, `storage.googleapis.com`, `translate.googleapis.com`, `pubsub.googleapis.com`, `logging.googleapis.com`, `secretmanager.googleapis.com`.
- Least-privilege Cloud Run service account granted: `roles/datastore.user`, `roles/storage.objectAdmin`, `roles/iam.serviceAccountTokenCreator`, `roles/aiplatform.user`, `roles/cloudtranslate.user`, `roles/pubsub.publisher`, `roles/logging.logWriter`.

### Step 1: Store Secrets in Secret Manager
```bash
printf "%s" "<YOUR_PUBSUB_TOKEN>" | gcloud secrets create PUBSUB_VERIFICATION_TOKEN --data-file=-
# Optional if using Gemini Developer Key instead of Vertex AI ADC:
printf "%s" "<YOUR_GEMINI_API_KEY>" | gcloud secrets create GEMINI_API_KEY --data-file=-
```

### Step 2: Deploy Firestore Security Rules & Composite Indexes
```bash
firebase deploy --only firestore:rules,firestore:indexes
```

### Step 3: Deploy Service (`resqnet`)
```bash
gcloud run deploy resqnet \
  --source . \
  --region asia-south1 \
  --platform managed \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 2 \
  --cpu 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,PERSISTENCE_BACKEND=auto,GCP_PROJECT_ID=<PROJECT_ID>,GCP_LOCATION=asia-south1,GCS_DOCUMENTS_BUCKET=<PRIVATE_BUCKET>,VERTEX_AI_ENABLED=true,CLOUD_LOGGING_ENABLED=true,CLOUD_TRANSLATION_ENABLED=true,AUTH_REQUIRED=true,ALLOW_DEV_ROLE_HEADERS=false,CORS_ORIGINS=https://resqnet-<HASH>.run.app" \
  --set-secrets "PUBSUB_VERIFICATION_TOKEN=PUBSUB_VERIFICATION_TOKEN:latest"
```

> **Persistence Warning**: Never rely on local SQLite inside Cloud Run container memory/disk across revisions or scale-to-zero events. Always set `GCP_PROJECT_ID` (for Firestore) or external `DATABASE_URL` (for Cloud SQL PostgreSQL) in deployed environments.

### Step 4: Verify & Inspect Logs
```bash
SERVICE_URL=$(gcloud run services describe resqnet --region asia-south1 --format="value(status.url)")
curl -fsS "${SERVICE_URL}/api/health"
gcloud run services logs read resqnet --region asia-south1 --limit 50
```

### Cleanup (Avoid Ongoing Charges)
```bash
gcloud run services delete resqnet --region asia-south1 --quiet
```
