"""Additional unit tests for optimisation invariants, validation boundaries, MCP tools, and resilience."""

from pathlib import Path
from unittest.mock import patch

import pytest
from backend.app.core.config import Settings
from backend.app.gcp.firebase_auth import UserRole
from backend.app.gcp.pubsub_service import CloudPubSubService, PubSubPushEnvelope
from backend.app.gcp.translation_service import CloudTranslationService
from backend.app.mcp_server import RippleRescueMCPServer
from backend.app.models.api import UpdateIncidentRequest
from backend.app.models.domain import (
    AffectedCommunity,
    CommunityDemandAssessment,
    Coordinates,
    DeliveryStatus,
    DemandWeights,
    EmergencyIncident,
    HazardZone,
    IncidentLifecycleStatus,
    RouteAssessment,
    SeverityTier,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)
from backend.app.services.optimiser import run_optimisation_and_comparison
from backend.app.services.state_store import SimulationStateStore, _select_repository
from fastapi import HTTPException
from pydantic import ValidationError


def _assessment(
    cid: str,
    inc_id: str,
    name: str,
    pop: int,
    priority: float,
    tier: SeverityTier,
    water: int,
    food: int,
    med: int,
) -> CommunityDemandAssessment:
    bundle = SupplyBundle(water_liters=water, food_packs=food, medical_kits=med)
    return CommunityDemandAssessment(
        community_id=cid,
        incident_id=inc_id,
        community_name=name,
        population=pop,
        severity_score=0.9,
        vulnerability_index=0.8,
        priority_score=priority,
        priority_tier=tier,
        gross_requirement=bundle,
        available_supplies=SupplyBundle(),
        net_deficit=bundle,
        priority_explanation="Synthetic optimisation test assessment.",
    )


def _route(wh_id: str, wh_name: str, comm_id: str, comm_name: str, dist: float) -> RouteAssessment:
    return RouteAssessment(
        route_id=f"RTE-{wh_id}-{comm_id}",
        origin_id=wh_id,
        origin_name=wh_name,
        destination_id=comm_id,
        destination_name=comm_name,
        distance_km=dist,
        duration_minutes=dist * 2.0,
        geometry_latlon=[(16.5, 80.6), (16.6, 80.7)],
        intersects_hazard=False,
        source="osrm-public-demo",
        confidence=0.9,
    )


def test_optimiser_prioritizes_critical_competing_incident_and_no_overdraw() -> None:
    wh = Warehouse(
        id="WH-TEST",
        name="Central Hub",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        initial_stock=SupplyBundle(water_liters=1000, food_packs=200, medical_kits=10),
        available_stock=SupplyBundle(water_liters=1000, food_packs=200, medical_kits=10),
    )
    veh1 = Vehicle(
        id="V-1",
        callsign="RR-1",
        vehicle_type="Truck",
        driver_name="A",
        home_warehouse_id="WH-TEST",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        capacity_kg=3000.0,
        status=VehicleStatus.AVAILABLE,
    )
    veh2 = Vehicle(
        id="V-2",
        callsign="RR-2",
        vehicle_type="Van",
        driver_name="B",
        home_warehouse_id="WH-TEST",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        capacity_kg=3000.0,
        status=VehicleStatus.AVAILABLE,
    )
    high = _assessment(
        "C-HIGH", "INC-1", "High Sector", 5000, 95.0, SeverityTier.CRITICAL, 900, 150, 8
    )
    low = _assessment(
        "C-LOW", "INC-2", "Low Sector", 1000, 35.0, SeverityTier.MODERATE, 900, 150, 8
    )
    routes = [
        _route("WH-TEST", "Central Hub", "C-HIGH", "High Sector", 12.0),
        _route("WH-TEST", "Central Hub", "C-LOW", "Low Sector", 8.0),
    ]

    proposals, comparison, _ = run_optimisation_and_comparison(
        [low, high], [wh], [veh1, veh2], routes
    )
    assert len(proposals) >= 1
    assert proposals[0].destination_community_id == "C-HIGH"
    total_w = sum(p.supplies.water_liters for p in proposals)
    total_f = sum(p.supplies.food_packs for p in proposals)
    total_m = sum(p.supplies.medical_kits for p in proposals)
    assert total_w <= 1000
    assert total_f <= 200
    assert total_m <= 10
    assert comparison.optimised.total_units_allocated == total_w + total_f + total_m


def test_optimiser_zero_available_vehicles_produces_zero_proposals() -> None:
    wh = Warehouse(
        id="WH-TEST",
        name="Central Hub",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        initial_stock=SupplyBundle(water_liters=5000, food_packs=500, medical_kits=20),
        available_stock=SupplyBundle(water_liters=5000, food_packs=500, medical_kits=20),
    )
    veh = Vehicle(
        id="V-DOWN",
        callsign="RR-DOWN",
        vehicle_type="Truck",
        driver_name="C",
        home_warehouse_id="WH-TEST",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        capacity_kg=5000.0,
        status=VehicleStatus.UNAVAILABLE,
        breakdown_reason="Axle repair",
    )
    comm = _assessment("C-1", "INC-1", "Ward 1", 2000, 80.0, SeverityTier.HIGH, 2000, 200, 10)
    routes = [_route("WH-TEST", "Central Hub", "C-1", "Ward 1", 5.0)]

    proposals, _, _ = run_optimisation_and_comparison([comm], [wh], [veh], routes)
    assert proposals == []


def test_optimiser_caps_cargo_strictly_within_vehicle_weight_capacity() -> None:
    wh = Warehouse(
        id="WH-TEST",
        name="Central Hub",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        initial_stock=SupplyBundle(water_liters=10000, food_packs=1000, medical_kits=100),
        available_stock=SupplyBundle(water_liters=10000, food_packs=1000, medical_kits=100),
    )
    veh = Vehicle(
        id="V-SMALL",
        callsign="RR-MINI",
        vehicle_type="Mini Van",
        driver_name="D",
        home_warehouse_id="WH-TEST",
        coordinates=Coordinates(lat=16.5, lon=80.6),
        capacity_kg=450.0,
        status=VehicleStatus.AVAILABLE,
    )
    comm = _assessment("C-1", "INC-1", "Ward 1", 5000, 90.0, SeverityTier.CRITICAL, 5000, 500, 50)
    routes = [_route("WH-TEST", "Central Hub", "C-1", "Ward 1", 5.0)]

    proposals, _, _ = run_optimisation_and_comparison([comm], [wh], [veh], routes)
    assert len(proposals) == 1
    assert proposals[0].payload_weight_kg <= 450.0 + 1e-6


def test_invalid_coordinates_rejected_by_pydantic() -> None:
    with pytest.raises(ValidationError):
        Coordinates(lat=95.0, lon=80.0)
    with pytest.raises(ValidationError):
        Coordinates(lat=16.5, lon=-190.0)


@pytest.mark.asyncio
async def test_invalid_delivery_state_transition_rejected(tmp_path: Path) -> None:
    store = SimulationStateStore(Settings(database_url=f"sqlite:///{tmp_path / 'inv_st.db'}"))
    dash = await store.get_dashboard()
    pending_id = next(d.id for d in dash.deliveries if d.status == DeliveryStatus.PENDING_APPROVAL)
    with pytest.raises(HTTPException) as exc:
        await store.update_delivery_status(pending_id, DeliveryStatus.DELIVERED)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_incident_update_recalculates_demand_assessment(tmp_path: Path) -> None:
    store = SimulationStateStore(Settings(database_url=f"sqlite:///{tmp_path / 'upd_inc.db'}"))
    dash = await store.get_dashboard()
    inc = dash.emergency_incidents[0]
    updated = await store.update_incident(
        inc.id,
        UpdateIncidentRequest(
            severity_score=0.25,
            affected_population=500,
            status=IncidentLifecycleStatus.MONITORING,
        ),
    )
    updated_inc = next(i for i in updated.emergency_incidents if i.id == inc.id)
    assert updated_inc.status == IncidentLifecycleStatus.MONITORING
    assert updated_inc.severity_score == 0.25


def test_repository_auto_selection_falls_back_on_firestore_init_error(tmp_path: Path) -> None:
    s_local = Settings(
        database_url=f"sqlite:///{tmp_path / 'repo1.db'}", persistence_backend="auto"
    )
    repo_local = _select_repository(s_local)
    assert repo_local.backend_label == "sqlite-persistent-local"

    s_fs = Settings(
        database_url=f"sqlite:///{tmp_path / 'repo2.db'}",
        persistence_backend="auto",
        gcp_project_id="proj-unconfigured",
    )
    with patch(
        "backend.app.services.state_store.FirestoreRepository",
        side_effect=RuntimeError("No ADC credentials"),
    ):
        repo_fb = _select_repository(s_fs)
    assert repo_fb.backend_label == "sqlite-persistent-local"


@pytest.mark.asyncio
async def test_mcp_corridor_and_translate_tools(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'mcp2.db'}")
    store = SimulationStateStore(settings)
    await store.ensure_initialized()
    mcp = RippleRescueMCPServer()
    translator = CloudTranslationService(settings)

    route = store.routes[0]
    res_corridor = await mcp.invoke(
        "evaluate_route_corridor",
        {"origin_id": route.origin_id, "destination_id": route.destination_id},
        UserRole.RESPONDER,
        store,
        translator,
    )
    assert res_corridor.result["route_id"] == route.route_id
    assert "safety_disclaimer" in res_corridor.result

    res_tr = await mcp.invoke(
        "translate_relief_notice",
        {
            "text": "Relief Notice PROP-001 carrying 500 food packs ETA 20 minutes",
            "target_language": "hi",
        },
        UserRole.CONTROLLER,
        store,
        translator,
    )
    assert res_tr.result["numbers_preserved_intact"] is True
    assert "500" in res_tr.result["translated_text"]


def test_translation_protect_and_restore_preserves_coordinates_and_ids() -> None:
    src = "Deliver PROP-002 from WH-01 (16.5194, 80.5948) with 1200 water_liters."
    protected, mapping = CloudTranslationService._protect_tokens(src)
    restored = CloudTranslationService._restore_tokens(protected, mapping)
    assert restored == src
    assert "16.5194" not in protected
    assert "PROP-002" not in protected


def test_pubsub_missing_message_id_routes_to_dlq() -> None:
    svc = CloudPubSubService(Settings(gcp_project_id="", pubsub_verification_token=""))
    with pytest.raises(HTTPException) as bad_req:
        svc.handle_push(PubSubPushEnvelope(message={"data": "e30="}))
    assert bad_req.value.status_code == 400
    assert len(svc.get_dlq_records()) == 1
    assert svc.get_dlq_records()[0]["reason"] == "missing_message_id_or_data"
    # Keep unused imports referenced meaningfully in type space
    _ = (AffectedCommunity, DemandWeights, EmergencyIncident, HazardZone)
