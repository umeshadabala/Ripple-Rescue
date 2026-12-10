# External & Google Cloud Integrations — Ripple-Rescue

This guide summarizes all external public APIs and Google Cloud integrations. For the complete GCP IAM, schema, and test matrix, see [GOOGLE_SERVICES.md](../GOOGLE_SERVICES.md).

---

## 1. Public Geographic & Weather Providers (`backend/app/providers/`)

| Provider Class | Upstream Service | Auth Key Required | Cache TTL & Rate Limit | Timeout & Fallback Behavior |
|---|---|---|---|---|
| `OpenMeteoWeatherProvider` (`weather_provider.py`) | Open-Meteo Forecast (`v1/forecast`) | None | `300s` TTL (`(round(lat,3), round(lon,3))`) | `8.0s` timeout. On error: retains stale cached reading (`is_stale=True`) or returns `deterministic-fallback` (`is_live=False`) |
| `CompositeGeocodingProvider` (`geocoding_provider.py`) | Primary: Open-Meteo Geocoding; Secondary: OSM Nominatim | None (`User-Agent: Ripple-Rescue/1.0`) | `3600s` TTL; `>=1.05s` asyncio spacing lock | `8.0s` timeout. Cascades automatically to Nominatim if primary fails or returns empty; reports explicit error string if both fail |
| `OSRMRoutingProvider` (`routing_provider.py`) | OSRM Public Demo (`router.project-osrm.org`) | None | `>=1.05s` asyncio spacing lock; `alternatives=true`; **`lon,lat` order** | `8.0s` timeout. Evaluates active `HazardZone` intersections; tries OSRM `alternatives`, perpendicular lateral detour waypoints, and finally `deterministic-local-fallback` (Haversine `1.32x` road multiplier + bypass arc geometry). Always sets `is_estimated=True` |
| `NasaEonetFeedProvider` (`disaster_feed_provider.py`) | NASA EONET v3 (`status=open&limit=8`) | None | `300s` TTL | `8.0s` timeout. Returns `connected=False` + cached stale snapshot or explicit outage message without fabricating disaster events |

---

## 2. Google Cloud Integrations (`backend/app/gcp/`)

| Service | Configuration Required for Live Mode | Behavior Without Credentials (Current Local Default) |
|---|---|---|
| Vertex AI / Gemini | `VERTEX_AI_ENABLED=true` + `GCP_PROJECT_ID` + ADC, or `GEMINI_API_KEY` | `deterministic-disabled`: uses deterministic template for briefings and notices |
| Cloud Firestore | `GCP_PROJECT_ID` + ADC (`PERSISTENCE_BACKEND=auto` or `firestore`) | Falls back automatically to `DatabaseRepository` (`sqlite:///./ripple_rescue.db` or `DATABASE_URL`) |
| Cloud Storage | `GCS_DOCUMENTS_BUCKET` + `GCP_PROJECT_ID` + ADC | Stores uploads privately under `LOCAL_DOCUMENTS_DIR` (`./data/documents`) with authenticated proxy downloads |
| Cloud Logging | `CLOUD_LOGGING_ENABLED=true` + ADC | Outputs structured correlated JSON logs to `stdout` (`StructuredJsonFormatter`) |
| Cloud Translation | `CLOUD_TRANSLATION_ENABLED=true` + `GCP_PROJECT_ID` + ADC | Uses token-preserving offline glossary (`deterministic-offline-preview`) for EN / TE / HI |
| Firebase Auth | `AUTH_REQUIRED=true` + `FIREBASE_PROJECT_ID` (or ADC) | Controlled local mode (`ALLOW_DEV_ROLE_HEADERS=true`) parses `X-Dev-Role` header cleanly |
| Cloud Pub/Sub | `GCP_PROJECT_ID` + `PUBSUB_TOPIC_ID` + ADC (`PUBSUB_VERIFICATION_TOKEN` for push) | Events continue through in-process `EventBus` (`/api/ws`); webhook push dedup + DLQ active locally |
| Cloud Run | GCP project + billing + Cloud Run Admin deploy | Configured via `Dockerfile` (`0.0.0.0:${PORT:-8080}`) |
