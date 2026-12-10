"""OSRM road routing provider with rate limiting, hazard avoidance, and location-agnostic fallback."""

import asyncio
import math
import time
from typing import Dict, List, Optional, Tuple

import httpx

from backend.app.core.config import Settings
from backend.app.models.domain import (
    Coordinates,
    HazardZone,
    RouteAssessment,
    SeverityTier,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _project_km(lat: float, lon: float, ref_lat: float, ref_lon: float) -> Tuple[float, float]:
    y = (lat - ref_lat) * 111.32
    x = (lon - ref_lon) * 111.32 * math.cos(math.radians(ref_lat))
    return x, y


def point_to_segment_distance_km(
    point: Coordinates, start: Tuple[float, float], end: Tuple[float, float]
) -> float:
    """Compute shortest distance in km from a hazard center to a route segment (lat, lon)."""
    px, py = _project_km(point.lat, point.lon, point.lat, point.lon)
    ax, ay = _project_km(start[0], start[1], point.lat, point.lon)
    bx, by = _project_km(end[0], end[1], point.lat, point.lon)
    dx = bx - ax
    dy = by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def find_intersecting_hazards(
    geometry_latlon: List[Tuple[float, float]], hazards: List[HazardZone]
) -> List[str]:
    """Return IDs of active hazards intersected by any segment of the route polyline."""
    if len(geometry_latlon) < 2:
        return []
    hit_ids: List[str] = []
    for hz in hazards:
        if not hz.active:
            continue
        for idx in range(len(geometry_latlon) - 1):
            dist = point_to_segment_distance_km(
                hz.coordinates, geometry_latlon[idx], geometry_latlon[idx + 1]
            )
            if dist <= hz.radius_km:
                hit_ids.append(hz.id)
                break
    return hit_ids


def _perpendicular_detour_waypoints(
    origin: Coordinates, destination: Coordinates, hazard: HazardZone
) -> List[Tuple[float, float]]:
    """Generate location-independent lateral bypass waypoints around a hazard circle."""
    mid_lat = (origin.lat + destination.lat) / 2.0
    mid_lon = (origin.lon + destination.lon) / 2.0
    dlat = destination.lat - origin.lat
    dlon = destination.lon - origin.lon
    norm = math.hypot(dlat, dlon) or 1e-6
    # Offset perpendicular to corridor by ~2.5 * hazard radius in degrees
    offset_deg = max(0.025, (hazard.radius_km * 2.5) / 111.32)
    perp_lat = -dlon / norm
    perp_lon = dlat / norm
    return [
        (round(mid_lat + perp_lat * offset_deg, 5), round(mid_lon + perp_lon * offset_deg, 5)),
        (round(mid_lat - perp_lat * offset_deg, 5), round(mid_lon - perp_lon * offset_deg, 5)),
        (
            round(hazard.coordinates.lat + perp_lat * offset_deg * 1.4, 5),
            round(hazard.coordinates.lon + perp_lon * offset_deg * 1.4, 5),
        ),
        (
            round(hazard.coordinates.lat - perp_lat * offset_deg * 1.4, 5),
            round(hazard.coordinates.lon - perp_lon * offset_deg * 1.4, 5),
        ),
    ]


class OSRMRoutingProvider:
    """Async OSRM routing provider with rate limiting, caching, and global bypass fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._rate_lock = asyncio.Lock()
        self._last_request_mono: float = 0.0
        self._route_cache: Dict[
            Tuple[float, float, float, float], List[Tuple[float, float, List[Tuple[float, float]]]]
        ] = {}

    def clear_cache(self) -> None:
        self._route_cache.clear()

    async def _respect_rate_limit(self) -> None:
        async with self._rate_lock:
            now = time.monotonic()
            elapsed = now - self._last_request_mono
            wait_needed = self.settings.osrm_min_interval_seconds - elapsed
            if wait_needed > 0:
                await asyncio.sleep(wait_needed)
            self._last_request_mono = time.monotonic()

    async def _fetch_osrm_candidates(
        self, origin: Coordinates, destination: Coordinates
    ) -> Tuple[List[Tuple[float, float, List[Tuple[float, float]]]], bool]:
        cache_key = (
            round(origin.lat, 4),
            round(origin.lon, 4),
            round(destination.lat, 4),
            round(destination.lon, 4),
        )
        if cache_key in self._route_cache:
            return self._route_cache[cache_key], True

        await self._respect_rate_limit()
        coord_path = (
            f"{origin.lon:.6f},{origin.lat:.6f};{destination.lon:.6f},{destination.lat:.6f}"
        )
        url = f"{self.settings.osrm_base_url}/route/v1/driving/{coord_path}"
        params = {
            "alternatives": "true",
            "overview": "full",
            "geometries": "geojson",
        }

        async with httpx.AsyncClient(timeout=self.settings.external_api_timeout_seconds) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        routes = payload.get("routes") or []
        if not routes:
            raise ValueError("OSRM returned zero routes.")

        parsed: List[Tuple[float, float, List[Tuple[float, float]]]] = []
        for route in routes:
            dist_km = round(float(route["distance"]) / 1000.0, 2)
            dur_min = round(float(route["duration"]) / 60.0, 1)
            coords_lonlat = (route.get("geometry") or {}).get("coordinates") or []
            latlon = [(float(pt[1]), float(pt[0])) for pt in coords_lonlat if len(pt) >= 2]
            if len(latlon) >= 2:
                parsed.append((dist_km, dur_min, latlon))

        if not parsed:
            raise ValueError("OSRM returned empty geometry.")

        self._route_cache[cache_key] = parsed
        return parsed, False

    def _build_local_fallback_route(
        self,
        route_id: str,
        origin_id: str,
        origin_name: str,
        origin: Coordinates,
        destination_id: str,
        destination_name: str,
        destination: Coordinates,
        hazards: List[HazardZone],
        weather_risk: SeverityTier,
    ) -> RouteAssessment:
        direct_pts = [(origin.lat, origin.lon), (destination.lat, destination.lon)]
        hits = find_intersecting_hazards(direct_pts, hazards)
        detour_applied = False
        geometry = direct_pts

        if hits:
            active_hits = [h for h in hazards if h.id in hits]
            candidates: List[Tuple[float, float]] = []
            for hz in active_hits:
                candidates.extend(_perpendicular_detour_waypoints(origin, destination, hz))
            for wp in candidates:
                candidate_geom = [
                    (origin.lat, origin.lon),
                    wp,
                    (destination.lat, destination.lon),
                ]
                if not find_intersecting_hazards(candidate_geom, hazards):
                    geometry = candidate_geom
                    detour_applied = True
                    hits = []
                    break

        straight_km = sum(
            haversine_km(geometry[i][0], geometry[i][1], geometry[i + 1][0], geometry[i + 1][1])
            for i in range(len(geometry) - 1)
        )
        road_km = round(max(0.8, straight_km * 1.28), 2)
        speed_kmh = 26.0 if weather_risk in (SeverityTier.HIGH, SeverityTier.CRITICAL) else 34.0
        duration_min = round((road_km / speed_kmh) * 60.0, 1)

        return RouteAssessment(
            route_id=route_id,
            origin_id=origin_id,
            origin_name=origin_name,
            destination_id=destination_id,
            destination_name=destination_name,
            distance_km=road_km,
            duration_minutes=duration_min,
            geometry_latlon=geometry,
            intersects_hazard=bool(hits),
            intersecting_hazard_ids=hits,
            weather_risk=weather_risk,
            detour_applied=detour_applied,
            source="deterministic-local-fallback",
            is_estimated=True,
            confidence=0.62 if not hits else 0.35,
        )

    async def assess_route(
        self,
        route_id: str,
        origin_id: str,
        origin_name: str,
        origin: Coordinates,
        destination_id: str,
        destination_name: str,
        destination: Coordinates,
        hazards: List[HazardZone],
        weather_risk: SeverityTier = SeverityTier.LOW,
    ) -> Tuple[RouteAssessment, Optional[str]]:
        try:
            candidates, was_cached = await self._fetch_osrm_candidates(origin, destination)
            evaluated = []
            for dist_km, dur_min, geom in candidates:
                hits = find_intersecting_hazards(geom, hazards)
                evaluated.append((bool(hits), dist_km, dur_min, geom, hits))

            evaluated.sort(key=lambda item: (item[0], item[1]))
            intersects, dist_km, dur_min, geom, hits = evaluated[0]

            # Adjust ETA modestly for severe weather risk
            weather_factor = (
                1.25
                if weather_risk == SeverityTier.CRITICAL
                else (1.15 if weather_risk == SeverityTier.HIGH else 1.0)
            )
            adjusted_dur = round(dur_min * weather_factor, 1)

            if intersects:
                detour = self._build_local_fallback_route(
                    route_id,
                    origin_id,
                    origin_name,
                    origin,
                    destination_id,
                    destination_name,
                    destination,
                    hazards,
                    weather_risk,
                )
                if not detour.intersects_hazard:
                    return (
                        detour,
                        f"OSRM corridor {origin_id}->{destination_id} crossed closure {hits}; applied advisory bypass corridor.",
                    )

            return (
                RouteAssessment(
                    route_id=route_id,
                    origin_id=origin_id,
                    origin_name=origin_name,
                    destination_id=destination_id,
                    destination_name=destination_name,
                    distance_km=dist_km,
                    duration_minutes=adjusted_dur,
                    geometry_latlon=geom,
                    intersects_hazard=intersects,
                    intersecting_hazard_ids=hits,
                    weather_risk=weather_risk,
                    detour_applied=False,
                    source="osrm-cached" if was_cached else "osrm-public-demo",
                    is_estimated=True,
                    confidence=0.90 if not intersects else 0.40,
                ),
                None,
            )
        except Exception as exc:
            fallback = self._build_local_fallback_route(
                route_id,
                origin_id,
                origin_name,
                origin,
                destination_id,
                destination_name,
                destination,
                hazards,
                weather_risk,
            )
            warn = (
                f"OSRM unavailable for {origin_id}->{destination_id} ({type(exc).__name__}); "
                "using deterministic local fallback estimate."
            )
            return fallback, warn
