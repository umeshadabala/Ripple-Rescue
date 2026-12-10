"""Global location geocoding provider using Open-Meteo Geocoding with Nominatim fallback."""

import asyncio
import time
from typing import Dict, List, Optional, Tuple

import httpx

from backend.app.core.config import Settings
from backend.app.models.domain import Coordinates, GeocodedLocation


class CompositeGeocodingProvider:
    """Rate-limited, cached public geocoding provider supporting any global place."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cache: Dict[str, Tuple[float, List[GeocodedLocation]]] = {}
        self._rate_lock = asyncio.Lock()
        self._last_request_mono = 0.0

    def clear_cache(self) -> None:
        self._cache.clear()

    async def _respect_rate_limit(self) -> None:
        async with self._rate_lock:
            now = time.monotonic()
            elapsed = now - self._last_request_mono
            wait_needed = self.settings.geocode_min_interval_seconds - elapsed
            if wait_needed > 0:
                await asyncio.sleep(wait_needed)
            self._last_request_mono = time.monotonic()

    async def search(
        self, query: str, limit: int = 5
    ) -> Tuple[List[GeocodedLocation], Optional[str]]:
        cleaned = query.strip()
        if len(cleaned) < 2:
            return [], "Search query must be at least 2 characters."

        cache_key = f"{cleaned.lower()}::{limit}"
        now_mono = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and (now_mono - cached[0]) < self.settings.geocode_cache_ttl_seconds:
            return [
                loc.model_copy(update={"source": "cached", "is_cached": True}) for loc in cached[1]
            ], None

        # Primary: Open-Meteo Geocoding API (fast, no API key required)
        try:
            await self._respect_rate_limit()
            async with httpx.AsyncClient(
                timeout=self.settings.external_api_timeout_seconds
            ) as client:
                resp = await client.get(
                    self.settings.open_meteo_geocoding_url,
                    params={"name": cleaned, "count": limit, "language": "en", "format": "json"},
                )
                resp.raise_for_status()
                payload = resp.json()

            items = payload.get("results") or []
            locations: List[GeocodedLocation] = []
            for item in items:
                lat = item.get("latitude")
                lon = item.get("longitude")
                name = str(item.get("name") or "").strip()
                if lat is None or lon is None or not name:
                    continue
                admin1 = str(item.get("admin1") or "").strip()
                country = str(item.get("country") or "").strip()
                parts = [p for p in (name, admin1, country) if p]
                locations.append(
                    GeocodedLocation(
                        name=name,
                        admin1=admin1,
                        country=country,
                        display_name=", ".join(parts),
                        coordinates=Coordinates(lat=float(lat), lon=float(lon)),
                        source="open-meteo-geocoding",
                        is_cached=False,
                    )
                )
            if locations:
                self._cache[cache_key] = (now_mono, locations)
                return locations, None
        except Exception as primary_exc:
            # Fall through to Nominatim
            primary_err = f"{type(primary_exc).__name__}"
        else:
            primary_err = "empty_results"

        # Secondary: OpenStreetMap Nominatim (with explicit User-Agent and rate limit)
        try:
            await self._respect_rate_limit()
            async with httpx.AsyncClient(
                timeout=self.settings.external_api_timeout_seconds,
                headers={"User-Agent": "Ripple-Rescue/1.0 (Emergency Logistics Platform)"},
            ) as client:
                resp = await client.get(
                    self.settings.nominatim_geocoding_url,
                    params={"q": cleaned, "format": "json", "limit": limit, "addressdetails": 1},
                )
                resp.raise_for_status()
                items = resp.json()

            locations = []
            if isinstance(items, list):
                for item in items:
                    lat_s = item.get("lat")
                    lon_s = item.get("lon")
                    display = str(item.get("display_name") or "").strip()
                    addr = item.get("address") or {}
                    name = str(
                        addr.get("city")
                        or addr.get("town")
                        or addr.get("village")
                        or addr.get("county")
                        or display.split(",")[0]
                    ).strip()
                    admin1 = str(addr.get("state") or addr.get("region") or "").strip()
                    country = str(addr.get("country") or "").strip()
                    if lat_s and lon_s and name:
                        locations.append(
                            GeocodedLocation(
                                name=name,
                                admin1=admin1,
                                country=country,
                                display_name=display or name,
                                coordinates=Coordinates(lat=float(lat_s), lon=float(lon_s)),
                                source="osm-nominatim",
                                is_cached=False,
                            )
                        )
            if locations:
                self._cache[cache_key] = (now_mono, locations)
                return locations, None
            return [], f"No geocoding results found for '{cleaned}'."
        except Exception as sec_exc:
            return (
                [],
                f"Geocoding providers unavailable ({primary_err} / {type(sec_exc).__name__}). "
                "You may still enter coordinates manually.",
            )
