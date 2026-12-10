"""External provider abstractions for weather, geocoding, routing, and disaster feeds."""

from typing import List, Optional, Protocol, Tuple

from backend.app.models.domain import (
    Coordinates,
    DisasterFeedStatus,
    GeocodedLocation,
    HazardZone,
    RouteAssessment,
    SeverityTier,
    WeatherObservation,
)


class WeatherProvider(Protocol):
    """Protocol for meteorological forecast providers."""

    def clear_cache(self) -> None: ...

    async def get_weather(
        self,
        location_name: str,
        coordinates: Coordinates,
        incident_id: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Tuple[WeatherObservation, Optional[str]]: ...


class GeocodingProvider(Protocol):
    """Protocol for location search / geocoding providers."""

    def clear_cache(self) -> None: ...

    async def search(
        self, query: str, limit: int = 5
    ) -> Tuple[List[GeocodedLocation], Optional[str]]: ...


class RoutingProvider(Protocol):
    """Protocol for road routing and corridor assessment providers."""

    def clear_cache(self) -> None: ...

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
    ) -> Tuple[RouteAssessment, Optional[str]]: ...


class DisasterFeedProvider(Protocol):
    """Protocol for authoritative public disaster event feeds."""

    def clear_cache(self) -> None: ...

    async def get_events(self, force_refresh: bool = False) -> DisasterFeedStatus: ...
