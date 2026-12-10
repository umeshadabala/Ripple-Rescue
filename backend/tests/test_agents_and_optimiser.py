"""Unit tests for specialist agents, deterministic optimiser, fallbacks, and edge cases."""

import pytest

from backend.app.agents.demand_agent import DemandAssessmentAgent
from backend.app.agents.fleet_agent import FleetManagementAgent
from backend.app.agents.inventory_agent import InventoryIntelligenceAgent
from backend.app.agents.orchestrator import EmergencyOrchestrator
from backend.app.core.config import Settings
from backend.app.models.domain import (
    AgentStatus,
    CommunityIncident,
    Coordinates,
    DemandWeights,
    HazardZone,
    RouteAssessment,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)
from backend.app.services.optimiser import run_optimisation_and_comparison
from backend.app.services.routing_client import RoutingClient, find_intersecting_hazards
from backend.app.services.scenario_data import (
    build_initial_communities,
    build_initial_hazards,
    build_initial_vehicles,
    build_initial_warehouses,
)
from backend.app.services.weather_client import WeatherClient


@pytest.mark.asyncio
async def test_demand_agent_calculations_and_weights():
    agent = DemandAssessmentAgent()
    communities = build_initial_communities()
    weights = DemandWeights(
        severity_weight=0.5,
        vulnerability_weight=0.2,
        population_weight=0.1,
        deficit_weight=0.2,
    )
    outputs, conf, source, explanation, warnings, assessments = await agent.run(
        communities, weights
    )
    assert len(assessments) == 3
    assert warnings == []
    assert conf > 0.9
    assert source == "deterministic-demand-model"
    # Highest severity community (COMM-01, 0.92) should rank #1
    assert assessments[0].community_id == "COMM-01"
    assert assessments[0].priority_score > assessments[1].priority_score
    assert assessments[0].net_deficit.water_liters > 0
    assert "severity" in assessments[0].priority_explanation


@pytest.mark.asyncio
async def test_empty_demand_handled_gracefully():
    agent = DemandAssessmentAgent()
    outputs, _, _, explanation, _, assessments = await agent.run([], DemandWeights())
    assert assessments == []
    assert outputs["communities_assessed"] == 0
    assert "Zero communities" in explanation


@pytest.mark.asyncio
async def test_weather_api_failure_uses_deterministic_fallback(monkeypatch):
    settings = Settings(open_meteo_base_url="http://127.0.0.1:1/invalid")
    client = WeatherClient(settings)

    async def broken_get(*args, **kwargs):
        raise RuntimeError("Simulated Open-Meteo outage")

    monkeypatch.setattr("httpx.AsyncClient.get", broken_get)
    obs, warning = await client.get_weather(
        "Bhavanipuram", Coordinates(lat=16.5194, lon=80.5948), force_refresh=True
    )
    assert obs.source == "deterministic-fallback"
    assert obs.is_live is False
    assert warning is not None
    assert "fallback" in warning.lower()


@pytest.mark.asyncio
async def test_route_api_failure_uses_local_fallback_and_avoids_hazard(monkeypatch):
    settings = Settings(
        osrm_base_url="http://127.0.0.1:1/invalid", osrm_min_interval_seconds=0.0
    )
    client = RoutingClient(settings)

    async def broken_get(*args, **kwargs):
        raise RuntimeError("Simulated OSRM outage")

    monkeypatch.setattr("httpx.AsyncClient.get", broken_get)
    hazards = build_initial_hazards()  # HZ-01 at Prakasham Barrage (16.5056, 80.6054)

    # Mangalagiri (south) -> Bhavanipuram (north) direct line crosses Prakasham Barrage
    route, warning = await client.assess_route(
        route_id="RTE-TEST",
        origin_id="WH-02",
        origin_name="Mangalagiri",
        origin=Coordinates(lat=16.4307, lon=80.5681),
        destination_id="COMM-01",
        destination_name="Bhavanipuram",
        destination=Coordinates(lat=16.5194, lon=80.5948),
        hazards=hazards,
    )
    assert route.source == "deterministic-local-fallback"
    assert route.detour_applied is True
    assert route.intersects_hazard is False
    assert route.distance_km > 0
    assert warning is not None


@pytest.mark.asyncio
async def test_zero_inventory_produces_zero_allocations_without_negative_stock():
    demand_agent = DemandAssessmentAgent()
    _, _, _, _, _, assessments = await demand_agent.run(
        build_initial_communities(), DemandWeights()
    )
    warehouses = build_initial_warehouses()
    for w in warehouses:
        w.available_stock = SupplyBundle(water_liters=0, food_packs=0, medical_kits=0)
    vehicles = build_initial_vehicles()
    routes = [
        RouteAssessment(
            route_id=f"R-{w.id}-{c.community_id}",
            origin_id=w.id,
            origin_name=w.name,
            destination_id=c.community_id,
            destination_name=c.community_name,
            distance_km=12.0,
            duration_minutes=20.0,
            geometry_latlon=[(w.coordinates.lat, w.coordinates.lon), (16.51, 80.60)],
            source="deterministic-local-fallback",
            confidence=0.6,
        )
        for w in warehouses
        for c in assessments
    ]

    proposals, comparison, warnings = run_optimisation_and_comparison(
        assessments, warehouses, vehicles, routes
    )
    assert proposals == []
    assert comparison.optimised.total_units_allocated == 0
    assert len(warnings) >= 1


@pytest.mark.asyncio
async def test_insufficient_stock_and_capacity_constraints_never_violated():
    demand_agent = DemandAssessmentAgent()
    _, _, _, _, _, assessments = await demand_agent.run(
        build_initial_communities(), DemandWeights()
    )
    warehouses = [
        Warehouse(
            id="WH-TINY",
            name="Tiny Depot",
            coordinates=Coordinates(lat=16.50, lon=80.65),
            initial_stock=SupplyBundle(water_liters=500, food_packs=100, medical_kits=20),
            available_stock=SupplyBundle(water_liters=500, food_packs=100, medical_kits=20),
        )
    ]
    vehicles = [
        Vehicle(
            id="VEH-SMALL",
            callsign="Small Van",
            vehicle_type="Van",
            home_warehouse_id="WH-TINY",
            coordinates=Coordinates(lat=16.50, lon=80.65),
            capacity_kg=400.0,
            status=VehicleStatus.AVAILABLE,
        )
    ]
    routes = [
        RouteAssessment(
            route_id=f"R-{a.community_id}",
            origin_id="WH-TINY",
            origin_name="Tiny Depot",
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

    proposals, _, _ = run_optimisation_and_comparison(
        assessments, warehouses, vehicles, routes
    )
    assert len(proposals) == 1
    p = proposals[0]
    assert p.payload_weight_kg <= 400.0
    assert p.supplies.medical_kits <= 20
    assert p.supplies.water_liters <= 500
    assert p.supplies.food_packs <= 100
    # Medical kits are prioritized over food/water when capacity is tight
    assert p.supplies.medical_kits == 20


@pytest.mark.asyncio
async def test_duplicate_vehicle_allocation_impossible_and_breakdown_respected():
    demand_agent = DemandAssessmentAgent()
    _, _, _, _, _, assessments = await demand_agent.run(
        build_initial_communities(), DemandWeights()
    )
    warehouses = build_initial_warehouses()
    vehicles = build_initial_vehicles()
    # Mark all but 1 vehicle unavailable (simulate widespread breakdown)
    for v in vehicles[1:]:
        v.status = VehicleStatus.UNAVAILABLE
        v.breakdown_reason = "Simulated breakdown"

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
        for w in warehouses
        for a in assessments
    ]

    proposals, comparison, _ = run_optimisation_and_comparison(
        assessments, warehouses, vehicles, routes
    )
    assert len(proposals) == 1
    assert proposals[0].vehicle_id == "VEH-01"
    assert proposals[0].payload_weight_kg <= vehicles[0].capacity_kg
    assert comparison.optimised.deliveries_count == 1


@pytest.mark.asyncio
async def test_baseline_vs_optimised_comparison_and_orchestrator_end_to_end(monkeypatch):
    # Force deterministic fallback on external APIs so unit test runs offline reliably
    async def broken_get(*args, **kwargs):
        raise RuntimeError("Offline test mode")

    monkeypatch.setattr("httpx.AsyncClient.get", broken_get)
    settings = Settings(osrm_min_interval_seconds=0.0, gemini_api_key="")
    wx_client = WeatherClient(settings)
    rt_client = RoutingClient(settings)
    orch = EmergencyOrchestrator(settings, wx_client, rt_client)

    output = await orch.run(
        communities=build_initial_communities(),
        warehouses=build_initial_warehouses(),
        vehicles=build_initial_vehicles(),
        hazards=build_initial_hazards(),
        weights=DemandWeights(),
    )

    assert len(output.agents) == 6
    assert len(output.timeline) == 10
    assert output.pipeline_duration_ms > 0
    assert all(
        a.status in (AgentStatus.COMPLETED, AgentStatus.DEGRADED) for a in output.agents
    )
    assert len(output.proposals) >= 3
    # No vehicle used more than once
    veh_ids = [p.vehicle_id for p in output.proposals]
    assert len(veh_ids) == len(set(veh_ids))
    # Optimised achieves strong critical priority coverage compared to baseline
    assert (
        output.optimisation.optimised.critical_priority_coverage_pct
        >= output.optimisation.baseline.critical_priority_coverage_pct
    )
    assert output.briefing.source == "deterministic-template"


@pytest.mark.asyncio
async def test_inventory_agent_detects_negative_stock():
    inv_agent = InventoryIntelligenceAgent()
    wh = build_initial_warehouses()[0]
    wh.available_stock.water_liters = -5
    with pytest.raises(ValueError, match="Negative stock"):
        await inv_agent.run([wh], [])


@pytest.mark.asyncio
async def test_fleet_agent_reports_unavailable_and_duplicate_warnings():
    flt_agent = FleetManagementAgent()
    vehicles = build_initial_vehicles()
    vehicles[0].status = VehicleStatus.ASSIGNED
    vehicles[0].assigned_delivery_id = "PROP-001"
    vehicles[1].status = VehicleStatus.ASSIGNED
    vehicles[1].assigned_delivery_id = "PROP-001"
    outputs, _, _, _, warnings, _ = await flt_agent.run(vehicles)
    assert outputs["assigned_count"] == 2
    assert any("Duplicate assignment" in w for w in warnings)


def test_hazard_intersection_math():
    hz = HazardZone(
        id="HZ-TEST",
        name="Bridge Closure",
        coordinates=Coordinates(lat=16.5056, lon=80.6054),
        radius_km=1.0,
        active=True,
        description="Test closure",
    )
    # Segment passing directly through hazard center
    hits = find_intersecting_hazards([(16.49, 80.60), (16.52, 80.61)], [hz])
    assert hits == ["HZ-TEST"]
    # Segment far away
    misses = find_intersecting_hazards([(16.55, 80.75), (16.53, 80.80)], [hz])
    assert misses == []
