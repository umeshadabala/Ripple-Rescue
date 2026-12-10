"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import List, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for local, Docker, and Cloud Run deployments."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Ripple-Rescue"
    app_env: str = "development"
    port: int = 8080
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"
    max_request_body_bytes: int = 6 * 1024 * 1024  # 6 MiB

    # Persistence ("auto" prefers Firestore when GCP_PROJECT_ID + ADC available, else SQLite/SQL)
    persistence_backend: Literal["auto", "firestore", "sqlite"] = "auto"
    database_url: str = "sqlite:///./ripple_rescue.db"

    # Google Cloud Project & Services
    gcp_project_id: str = ""
    gcp_location: str = "asia-south1"
    firestore_database: str = "(default)"
    gcs_documents_bucket: str = ""
    pubsub_topic_id: str = "ripple-rescue-events"
    pubsub_dlq_topic_id: str = "ripple-rescue-events-dlq"
    pubsub_verification_token: str = ""
    cloud_logging_enabled: bool = False
    cloud_translation_enabled: bool = False

    # Firebase Auth & RBAC
    auth_required: bool = False
    allow_dev_role_headers: bool = True
    firebase_project_id: str = ""

    # Vertex AI / Gemini
    vertex_ai_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Public APIs
    open_meteo_base_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    nominatim_geocoding_url: str = "https://nominatim.openstreetmap.org/search"
    osrm_base_url: str = "https://router.project-osrm.org"
    disaster_feed_url: str = "https://eonet.gsfc.nasa.gov/api/v3/events"

    external_api_timeout_seconds: float = 8.0
    weather_cache_ttl_seconds: int = 300
    geocode_cache_ttl_seconds: int = 3600
    disaster_feed_cache_ttl_seconds: int = 300
    osrm_min_interval_seconds: float = 1.05
    geocode_min_interval_seconds: float = 1.05

    # Local fallback storage directory for documents when GCS bucket is not configured
    local_documents_dir: str = "./data/documents"

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins safely."""
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:8080"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
