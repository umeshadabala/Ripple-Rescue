"""API integration tests for Ripple-Rescue endpoints, transitions, and validation."""

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.rate_limiter import simulation_rate_limiter
from backend.app.main import create_app
from backend.app.services.state_store import SimulationStateStore


@pytest.fixture
def client(monkeypatch):
    # Ensure tests never depend on external network availability
    async def offline_get(*args, **kwargs):
        raise RuntimeError("Offline test environment")

    monkeypatch.setattr("httpx.AsyncClient.get", offline_get)
    simulation_rate_limiter.reset()
    settings = Settings(osrm_min_interval_seconds=0.0, gemini_api_key="")
    store = SimulationStateStore(settings)
    app = create_app(settings=settings, store=store)
    return TestClient(app)


def test_health_and_read_endpoints(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["gemini_configured"] is False
    assert "api_key" not in str(body).lower()

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert len(d["incidents"]) == 3
    assert len(d["warehouses"]) == 2
    assert len(d["vehicles"]) == 5
    assert len(d["agents"]) == 6
    assert len(d["deliveries"]) >= 1

    for path in (
        "/api/incidents",
        "/api/inventory",
        "/api/fleet",
        "/api/agents",
        "/api/weather",
        "/api/deliveries",
        "/api/routes",
    ):
        r = client.get(path)
        assert r.status_code == 200, f"Failed GET {path}: {r.text}"


def test_delivery_approval_status_transitions_and_stock_consistency(client: TestClient):
    dash = client.get("/api/dashboard").json()
    proposal = dash["deliveries"][0]
    prop_id = proposal["id"]
    wh_id = proposal["source_warehouse_id"]

    inv_before = client.get("/api/inventory").json()
    wh_before = next(w for w in inv_before["warehouses"] if w["id"] == wh_id)

    # Approve proposal
    app_res = client.post(f"/api/deliveries/{prop_id}/approve")
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "APPROVED"

    # Duplicate approval must fail with 409
    dup_res = client.post(f"/api/deliveries/{prop_id}/approve")
    assert dup_res.status_code == 409

    # Check stock moved from available -> reserved accurately
    inv_after_app = client.get("/api/inventory").json()
    wh_after_app = next(w for w in inv_after_app["warehouses"] if w["id"] == wh_id)
    assert (
        wh_after_app["available_stock"]["water_liters"]
        == wh_before["available_stock"]["water_liters"] - proposal["supplies"]["water_liters"]
    )
    assert (
        wh_after_app["reserved_stock"]["water_liters"]
        == wh_before["reserved_stock"]["water_liters"] + proposal["supplies"]["water_liters"]
    )

    # Invalid skip transition APPROVED -> DELIVERED must fail with 409
    bad_trans = client.post(
        f"/api/deliveries/{prop_id}/status", json={"status": "DELIVERED"}
    )
    assert bad_trans.status_code == 409

    # Valid progression: APPROVED -> DISPATCHED -> IN_TRANSIT -> DELIVERED
    r1 = client.post(f"/api/deliveries/{prop_id}/status", json={"status": "DISPATCHED"})
    assert r1.status_code == 200
    assert r1.json()["status"] == "DISPATCHED"

    inv_disp = client.get("/api/inventory").json()
    wh_disp = next(w for w in inv_disp["warehouses"] if w["id"] == wh_id)
    assert wh_disp["reserved_stock"]["water_liters"] == 0
    assert (
        wh_disp["dispatched_stock"]["water_liters"]
        == wh_before["dispatched_stock"]["water_liters"] + proposal["supplies"]["water_liters"]
    )

    r2 = client.post(f"/api/deliveries/{prop_id}/status", json={"status": "IN_TRANSIT"})
    assert r2.status_code == 200
    assert r2.json()["status"] == "IN_TRANSIT"

    r3 = client.post(f"/api/deliveries/{prop_id}/status", json={"status": "DELIVERED"})
    assert r3.status_code == 200
    assert r3.json()["status"] == "DELIVERED"

    # Vehicle should return to AVAILABLE after delivery completion
    fleet = client.get("/api/fleet").json()
    veh = next(v for v in fleet["vehicles"] if v["id"] == proposal["vehicle_id"])
    assert veh["status"] == "AVAILABLE"
    assert veh["assigned_delivery_id"] is None


def test_scenario_mutations_validation_and_reset(client: TestClient):
    # Invalid coordinates on add_road_closure -> 422
    bad_coords = client.post(
        "/api/simulation/scenario",
        json={
            "action": "add_road_closure",
            "name": "Invalid Point",
            "coordinates": {"lat": 199.0, "lon": 80.6},
        },
    )
    assert bad_coords.status_code == 422

    # Toggle vehicle breakdown on VEH-01
    brk = client.post(
        "/api/simulation/scenario",
        json={
            "action": "toggle_vehicle_breakdown",
            "target_id": "VEH-01",
            "reason": "Engine overheat",
        },
    )
    assert brk.status_code == 200
    veh1 = next(v for v in brk.json()["vehicles"] if v["id"] == "VEH-01")
    assert veh1["status"] == "UNAVAILABLE"

    # Toggle road closure HZ-02 ON
    cls_res = client.post(
        "/api/simulation/scenario",
        json={"action": "toggle_road_closure", "target_id": "HZ-02", "active": True},
    )
    assert cls_res.status_code == 200
    hz2 = next(h for h in cls_res.json()["hazards"] if h["id"] == "HZ-02")
    assert hz2["active"] is True

    # Run simulation explicitly
    run_res = client.post("/api/simulation/run", json={"refresh_weather": False})
    assert run_res.status_code == 200
    assert run_res.json()["simulation_tick"] >= 3

    # Reset scenario restores clean baseline
    rst_res = client.post("/api/simulation/reset")
    assert rst_res.status_code == 200
    rst_body = rst_res.json()
    veh1_rst = next(v for v in rst_body["vehicles"] if v["id"] == "VEH-01")
    hz2_rst = next(h for h in rst_body["hazards"] if h["id"] == "HZ-02")
    assert veh1_rst["status"] == "AVAILABLE"
    assert hz2_rst["active"] is False


def test_rate_limiter_and_gemini_fallback_safety(monkeypatch):
    async def offline_get(*args, **kwargs):
        raise RuntimeError("Offline test environment")

    monkeypatch.setattr("httpx.AsyncClient.get", offline_get)
    simulation_rate_limiter.reset()
    settings = Settings(
        osrm_min_interval_seconds=0.0,
        gemini_api_key="invalid-placeholder-key",
    )
    app = create_app(settings=settings, store=SimulationStateStore(settings))
    client = TestClient(app)

    # Invalid Gemini key must fall back gracefully without crashing
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    assert dash.json()["briefing"]["source"] == "deterministic-template"

    # Unknown API route returns 404 JSON
    missing = client.get("/api/nonexistent")
    assert missing.status_code == 404

    # Rate limit triggers HTTP 429 after 30 requests in 60s window
    simulation_rate_limiter.reset()
    for _ in range(30):
        r = client.post("/api/simulation/run", json={})
        assert r.status_code == 200
    blocked = client.post("/api/simulation/run", json={})
    assert blocked.status_code == 429
    simulation_rate_limiter.reset()

