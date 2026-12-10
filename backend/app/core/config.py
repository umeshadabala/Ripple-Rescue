"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings with safe defaults for local and Cloud Run deployment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Ripple-Rescue"
    app_env: str = "development"
    port: int = 8080
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    open_meteo_base_url: str = "https://api.open-meteo.com/v1/forecast"
    osrm_base_url: str = "https://router.project-osrm.org"
    external_api_timeout_seconds: float = 8.0
    weather_cache_ttl_seconds: int = 300
    osrm_min_interval_seconds: float = 1.05

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins safely."""
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:8080"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
