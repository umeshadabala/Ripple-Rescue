"""Comprehensive unit tests for 9 specialist agents, providers, optimiser, and DB persistence."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from backend.app.agents.demand_agent import DemandForecastingAgent
from backend.app.agents.emergency_agent import EmergencyAssessmentAgent
from backend.app.agents.fleet_agent import FleetManagementAgent
from backend.app.agents.inventory_agent import InventoryIntelligenceAgent
from backend.app.agents.orchestrator import EmergencyOrchestrator
from backend.app.core.config import Settings
from backend.app.db.database import DatabaseRepository
from backend.app.models.domain import (
    AgentStatus,
    Coordinates,
    DemandWeights,
    HazardZone,
    RouteAssessment,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)
from backend.app.providers.disaster_feed_provider import NasaEonetFeedProvider
from backend.app.providers.geocoding_provider import CompositeGeocodingProvider
from backend.app.providers.routing_provider import OSRMRoutingProvider, find_intersecting_hazards
from backend.app.providers.weather_provider import OpenMeteoWeatherProvider
from backend.app.services.event_bus import EventBus
from backend.app.services.optimiser import run_optimisation_and_comparison
from backend.app.services.scenario_data import build_scenario, list_scenarios


@pytest.mark.asyncio
async def test_weather_provider_live_cache_and_stale_retention(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(weather_cache_ttl_seconds=300)
    provider = OpenMeteoWeatherProvider(settings)
    calls = 0

    async def fake_get(
        _self: httpx.AsyncClient, url: str, params: Any = None, **_kwargs: Any
    ) -> httpx.Response:
        nonlocal calls
        calls += 1
        req = httpx.Request("GET", str(url), params=params)
        if calls == 1:
            return httpx.Response(
                200,
                request=req,
                json={
                    "current": {
                        "time": "2026-12-10T08:00",
                        "temperature_2m": 29.4,
                        "precipitation": 16.2,
                        "weather_code": 65,
                        "wind_speed_10m": 38.0,
                    },
                    "hourly": {"precipitation_probability": [85]},
                },
            )
        raise RuntimeError("Upstream Open-Meteo timeout")

    monkeypatch.setattr("httpx.AsyncClient.get", fake_get)
    coords = Coordinates(lat=16.5194, lon=80.5948)

    obs1, warn1 = await provider.get_weather("Bhavanipuram", coords, incident_id="INC-1")
    assert warn1 is None
    assert obs1.source == "open-meteo-live"
    assert obs1.is_live is True
    assert obs1.is_cached is False
    assert "Heavy Rainfall" in obs1.hazards_detected
    assert obs1.risk_level.value == "CRITICAL"

    obs2, warn2 = await provider.get_weather("Bhavanipuram", coords, incident_id="INC-1")
    assert warn2 is None
    assert obs2.source == "open-meteo-cached"
    assert obs2.is_cached is True
    assert obs2.is_stale is False
    assert calls == 1

    obs3, warn3 = await provider.get_weather(
        "Bhavanipuram", coords, incident_id="INC-1", force_refresh=True
    )
    assert warn3 is not None
    assert obs3.source == "open-meteo-cached"
    assert obs3.is_stale is True
    assert obs3.temperature_c == 29.4


@pytest.mark.asyncio
async def test_weather_provider_cold_failure_uses_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = OpenMeteoWeatherProvider(Settings())

    async def broken_get(_self: httpx.AsyncClient, _url: str, **_kwargs: Any) -> httpx.Response:
        raise RuntimeError("Network unreachable")

    monkeypatch.setattr("httpx.AsyncClient.get", broken_get)
    obs, warn = await provider.get_weather("Test City", Coordinates(lat=10.0, lon=20.0))
    assert obs.source == "deterministic-fallback"
    assert obs.is_live is False
    assert obs.is_stale is True
    assert warn is not None


@pytest.mark.asyncio
async def test_geocoding_provider_primary_fallback_and_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(geocode_min_interval_seconds=0.0, geocode_cache_ttl_seconds=3600)
    geo = CompositeGeocodingProvider(settings)

    async def fake_get(
        _self: httpx.AsyncClient, url: str, params: Any = None, **_kwargs: Any
    ) -> httpx.Response:
        req = httpx.Request("GET", str(url), params=params)
        if "geocoding-api.open-meteo.com" in str(url):
            if params and params.get("name") == "FallbackCity":
                return httpx.Response(200, request=req, json={"results": []})
            return httpx.Response(
                200,
                request=req,
                json={
                    "results": [
                        {
                            "name": "Chennai",
                            "admin1": "Tamil Nadu",
                            "country": "India",
                            "latitude": 13.0827,
                            "longitude": 80.2707,
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            request=req,
            json=[
                {
                    "lat": "35.6762",
                    "lon": "139.6503",
                    "display_name": "Tokyo, Japan",
                    "address": {"city": "Tokyo", "country": "Japan"},
                }
            ],
        )

    monkeypatch.setattr("httpx.AsyncClient.get", fake_get)
    res1, err1 = await geo.search("Chennai", limit=3)
    assert err1 is None
    assert len(res1) == 1
    assert res1[0].source == "open-meteo-geocoding"
    assert res1[0].coordinates.lat == 13.0827

    res_cached, _ = await geo.search("Chennai", limit=3)
    assert res_cached[0].source == "cached"
    assert res_cached[0].is_cached is True

    res2, err2 = await geo.search("FallbackCity", limit=3)
    assert err2 is None
    assert res2[0].name == "Tokyo"
    assert res2[0].source == "osm-nominatim"


@pytest.mark.asyncio
async def test_disaster_feed_provider_success_and_outage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = NasaEonetFeedProvider(Settings())

    async def ok_get(_self: httpx.AsyncClient, url: str, **_kwargs: Any) -> httpx.Response:
        req = httpx.Request("GET", str(url))
        return httpx.Response(
            200,
            request=req,
            json={
                "events": [
                    {
                        "id": "EONET_1",
                        "title": "Flood in Bay of Bengal",
                        "link": "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_1",
                        "categories": [{"title": "Floods"}],
                        "geometry": [{"date": "2026-12-10T06:00:00Z", "coordinates": [80.6, 16.5]}],
                    }
                ]
            },
        )

    monkeypatch.setattr("httpx.AsyncClient.get", ok_get)
    feed_ok = await provider.get_events(force_refresh=True)
    assert feed_ok.connected is True
    assert len(feed_ok.items) == 1
    assert feed_ok.items[0].coordinates is not None

    async def fail_get(_self: httpx.AsyncClient, _url: str, **_kwargs: Any) -> httpx.Response:
        raise RuntimeError("EONET offline")

    monkeypatch.setattr("httpx.AsyncClient.get", fail_get)
    feed_stale = await provider.get_events(force_refresh=True)
    assert feed_stale.connected is False
    assert feed_stale.is_stale is True
    assert feed_stale.error is not None
    assert len(feed_stale.items) == 1


@pytest.mark.asyncio
async def test_routing_provider_osrm_and_global_bypass_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(osrm_min_interval_seconds=0.0)
    router = OSRMRoutingProvider(settings)

    async def fail_get(_self: httpx.AsyncClient, _url: str, **_kwargs: Any) -> httpx.Response:
        raise RuntimeError("OSRM down")

    monkeypatch.setattr("httpx.AsyncClient.get", fail_get)
    seed = build_scenario("manila-typhoon")
    wh = seed.warehouses[0]
    comm = seed.communities[0]

    mid = Coordinates(
        lat=(wh.coordinates.lat + comm.coordinates.lat) / 2.0,
        lon=(wh.coordinates.lon + comm.coordinates.lon) / 2.0,
    )
    hz = HazardZone(
        id="HZ-MID",
        name="Midpoint Closure",
        coordinates=mid,
        radius_km=1.2,
        active=True,
        description="Test closure in Manila",
    )
    route, warn = await router.assess_route(
        "RTE-MNL", wh.id, wh.name, wh.coordinates, comm.id, comm.name, comm.coordinates, [hz]
    )
    assert route.source == "deterministic-local-fallback"
    assert route.detour_applied is True
    assert route.intersects_hazard is False
    assert warn is not None


@pytest.mark.asyncio
async def test_nine_agent_orchestrator_with_retry_and_multi_scenarios(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    weather_calls = 0

    async def flaky_get(_self: httpx.AsyncClient, url: str, **_kwargs: Any) -> httpx.Response:
        nonlocal weather_calls
        if "open-meteo.com" in str(url):
            weather_calls += 1
            if weather_calls == 1:
                raise RuntimeError("Transient weather glitch")
            req = httpx.Request("GET", str(url))
            return httpx.Response(
                200,
                request=req,
                json={
                    "current": {
                        "time": "2026-12-10T08:00",
                        "temperature_2m": 18.0,
                        "precipitation": 9.0,
                        "weather_code": 63,
                        "wind_speed_10m": 28.0,
                    },
                    "hourly": {"precipitation_probability": [75]},
                },
            )
        raise RuntimeError("Offline EONET/OSRM")

    monkeypatch.setattr("httpx.AsyncClient.get", flaky_get)
    settings = Settings(osrm_min_interval_seconds=0.0, gemini_api_key="")
    bus = EventBus()
    orch = EmergencyOrchestrator(
        settings=settings,
        weather_provider=OpenMeteoWeatherProvider(settings),
        routing_provider=OSRMRoutingProvider(settings),
        disaster_feed_provider=NasaEonetFeedProvider(settings),
        event_bus=bus,
    )

    for scenario in list_scenarios():
        seed = build_scenario(scenario.id)
        out = await orch.run(
            scenario_id=scenario.id,
            emergency_incidents=seed.emergency_incidents,
            communities=seed.communities,
            warehouses=seed.warehouses,
            vehicles=seed.vehicles,
            hazards=seed.hazards,
            weights=DemandWeights(),
        )
        assert len(out.agents) == 9
        assert len(out.timeline) == 9
        assert out.run_trace.agents_executed == 9
        assert out.run_trace.verification_passed is True
        assert all(a.status in (AgentStatus.COMPLETED, AgentStatus.DEGRADED) for a in out.agents)
        assert len(out.proposals) >= 1
        assert len(bus.get_history()) >= 9


@pytest.mark.asyncio
async def test_optimiser_constraints_partial_fulfilment_and_zero_stock() -> None:
    seed = build_scenario("vijayawada-flood")
    emg_agent = EmergencyAssessmentAgent()
    _, _, _, _, _, _, inc_assess = await emg_agent.run(seed.emergency_incidents, [], seed.hazards)
    dem_agent = DemandForecastingAgent()
    _, _, _, _, _, _, assessments = await dem_agent.run(
        seed.communities, inc_assess, DemandWeights()
    )

    zero_whs = [wh.model_copy(update={"available_stock": SupplyBundle()}) for wh in seed.warehouses]
    routes = [
        RouteAssessment(
            route_id=f"R-{w.id}-{a.community_id}",
            origin_id=w.id,
            origin_name=w.name,
            destination_id=a.community_id,
            destination_name=a.community_name,
            distance_km=10.0,
            duration_minutes=18.0,
            geometry_latlon=[(w.coordinates.lat, w.coordinates.lon), (16.51, 80.60)],
            source="deterministic-local-fallback",
            confidence=0.7,
        )
        for w in zero_whs
        for a in assessments
    ]
    props_zero, _, warn_zero = run_optimisation_and_comparison(
        assessments, zero_whs, seed.vehicles, routes
    )
    assert props_zero == []
    assert len(warn_zero) >= 1

    tiny_wh = Warehouse(
        id="WH-CAP",
        name="Cap Depot",
        coordinates=Coordinates(lat=16.50, lon=80.65),
        initial_stock=SupplyBundle(water_liters=500, food_packs=100, medical_kits=20),
        available_stock=SupplyBundle(water_liters=500, food_packs=100, medical_kits=20),
    )
    tiny_veh = Vehicle(
        id="VEH-CAP",
        callsign="Tiny Van",
        vehicle_type="Van",
        home_warehouse_id="WH-CAP",
        coordinates=Coordinates(lat=16.50, lon=80.65),
        capacity_kg=400.0,
        status=VehicleStatus.AVAILABLE,
    )
    tiny_routes = [
        RouteAssessment(
            route_id=f"R-CAP-{a.community_id}",
            origin_id="WH-CAP",
            origin_name="Cap Depot",
            destination_id=a.community_id,
            destination_name=a.community_name,
            distance_km=8.0,
            duration_minutes=15.0,
            geometry_latlon=[(16.50, 80.65), (16.52, 80.60)],
            source="deterministic-local-fallback",
            confidence=0.7,
        )
        for a in assessments
    ]
    props_cap, comp_cap, _ = run_optimisation_and_comparison(
        assessments, [tiny_wh], [tiny_veh], tiny_routes
    )
    assert len(props_cap) == 1
    assert props_cap[0].payload_weight_kg <= 400.0
    assert props_cap[0].supplies.medical_kits == 20
    assert comp_cap.optimised.fulfilled_demand_pct < 100.0


@pytest.mark.asyncio
async def test_inventory_and_fleet_invariants_and_database_migrations(
    tmp_path: Path,
) -> None:
    inv = InventoryIntelligenceAgent()
    wh = build_scenario("vijayawada-flood").warehouses[0]
    wh.available_stock.water_liters = -1
    with pytest.raises(ValueError, match="Negative stock"):
        await inv.run([wh], [])

    flt = FleetManagementAgent()
    vehicles = build_scenario("vijayawada-flood").vehicles
    vehicles[0].status = VehicleStatus.ASSIGNED
    vehicles[0].assigned_delivery_id = "PROP-DUP"
    vehicles[1].status = VehicleStatus.ASSIGNED
    vehicles[1].assigned_delivery_id = "PROP-DUP"
    _, _, _, _, warnings, _, _ = await flt.run(vehicles)
    assert any("Duplicate assignment" in w for w in warnings)

    db_file = tmp_path / "test_rr.db"
    repo = DatabaseRepository(f"sqlite:///{db_file}")
    assert repo.backend_label == "sqlite-persistent-local"
    assert repo.load_snapshot() is None

    hz = HazardZone(
        id="HZ-T",
        name="Bridge",
        coordinates=Coordinates(lat=16.5056, lon=80.6054),
        radius_km=1.0,
        active=True,
        description="Test",
    )
    assert find_intersecting_hazards([(16.49, 80.60), (16.52, 80.61)], [hz]) == ["HZ-T"]
