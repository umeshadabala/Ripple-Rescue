"""API, persistence, concurrency, and WebSocket integration tests for Ripple-Rescue."""

import asyncio
from pathlib import Path
from typing import Any, Tuple

import httpx
import pytest
from backend.app.core.config import Settings
from backend.app.core.rate_limiter import simulation_rate_limiter
from backend.app.main import create_app
from backend.app.services.state_store import SimulationStateStore
from fastapi.testclient import TestClient


@pytest.fixture
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Tuple[Settings, Path]:
    async def offline_get(_self: httpx.AsyncClient, _url: str, **_kwargs: Any) -> httpx.Response:
        raise RuntimeError("Offline test environment")

    monkeypatch.setattr("httpx.AsyncClient.get", offline_get)
    simulation_rate_limiter.reset()
    db_path = tmp_path / "integration_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        osrm_min_interval_seconds=0.0,
        geocode_min_interval_seconds=0.0,
        gemini_api_key="",
    )
    return settings, db_path


@pytest.fixture
def client(isolated_env: Tuple[Settings, Path]) -> TestClient:
    settings, _ = isolated_env
    store = SimulationStateStore(settings)
    app = create_app(settings=settings, store=store)
    return TestClient(app)


def test_health_and_all_read_endpoints(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_backend"] == "sqlite-persistent-local"
    assert body["active_scenario_id"] == "vijayawada-flood"
    assert "api_key" not in str(body).lower()

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert len(d["available_scenarios"]) == 3
    assert len(d["emergency_incidents"]) == 2
    assert len(d["incidents"]) == 3
    assert len(d["agents"]) == 9
    assert len(d["run_history"]) >= 1
    assert len(d["audit_log"]) >= 1

    for path in (
        "/api/scenarios",
        "/api/incidents",
        "/api/inventory",
        "/api/fleet",
        "/api/agents",
        "/api/weather",
        "/api/deliveries",
        "/api/routes",
        "/api/events/history",
    ):
        r = client.get(path)
        assert r.status_code == 200, f"GET {path} failed: {r.text}"


def test_multi_location_scenario_switching_and_custom_creation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sw1 = client.post("/api/scenarios/switch", json={"scenario_id": "himachal-cyclone"})
    assert sw1.status_code == 200
    assert sw1.json()["active_scenario_id"] == "himachal-cyclone"
    assert sw1.json()["emergency_incidents"][0]["region"] == "Himachal Pradesh"

    sw2 = client.post("/api/scenarios/switch", json={"scenario_id": "manila-typhoon"})
    assert sw2.status_code == 200
    assert sw2.json()["active_scenario_id"] == "manila-typhoon"
    assert sw2.json()["emergency_incidents"][0]["country"] == "Philippines"

    sw_bad = client.post("/api/scenarios/switch", json={"scenario_id": "unknown-place"})
    assert sw_bad.status_code == 404

    async def mock_geo_get(
        _self: httpx.AsyncClient, url: str, params: Any = None, **_kwargs: Any
    ) -> httpx.Response:
        req = httpx.Request("GET", str(url), params=params)
        if "geocoding-api.open-meteo.com" in str(url):
            return httpx.Response(
                200,
                request=req,
                json={
                    "results": [
                        {
                            "name": "Guwahati",
                            "admin1": "Assam",
                            "country": "India",
                            "latitude": 26.1445,
                            "longitude": 91.7362,
                        }
                    ]
                },
            )
        raise RuntimeError("Offline other")

    monkeypatch.setattr("httpx.AsyncClient.get", mock_geo_get)
    geo_res = client.get("/api/geocode?q=Guwahati")
    assert geo_res.status_code == 200
    assert geo_res.json()["results"][0]["name"] == "Guwahati"

    wh_res = client.post(
        "/api/warehouses",
        json={
            "name": "Guwahati Relief Hub",
            "region": "Assam",
            "country": "India",
            "coordinates": {"lat": 26.16, "lon": 91.75},
            "initial_stock": {"water_liters": 5000, "food_packs": 1500, "medical_kits": 100},
        },
    )
    assert wh_res.status_code == 200
    new_wh_id = wh_res.json()["warehouses"][-1]["id"]

    stk_res = client.put(
        f"/api/warehouses/{new_wh_id}/stock",
        json={"water_liters": 7500, "food_packs": 2000, "medical_kits": 120},
    )
    assert stk_res.status_code == 200

    veh_res = client.post(
        "/api/vehicles",
        json={
            "callsign": "AS-01-RR-900",
            "vehicle_type": "4x4 Flood Truck",
            "driver_name": "B. Das",
            "home_warehouse_id": new_wh_id,
            "capacity_kg": 6000,
        },
    )
    assert veh_res.status_code == 200

    inc_res = client.post(
        "/api/incidents",
        json={
            "title": "Brahmaputra Embankment Breach",
            "incident_type": "Riverine Flood",
            "location_name": "Guwahati Riverside",
            "region": "Assam",
            "country": "India",
            "coordinates": {"lat": 26.1445, "lon": 91.7362},
            "severity_score": 0.91,
            "affected_population": 3500,
            "notes": "Custom multi-location incident",
        },
    )
    assert inc_res.status_code == 200
    inc_id = inc_res.json()["emergency_incidents"][-1]["id"]

    upd_res = client.patch(f"/api/incidents/{inc_id}", json={"severity_score": 0.95})
    assert upd_res.status_code == 200

    comm_res = client.post(
        "/api/communities",
        json={
            "incident_id": inc_id,
            "name": "Dispur Relief Camp",
            "district": "Kamrup Metro",
            "coordinates": {"lat": 26.135, "lon": 91.79},
            "population": 1800,
            "severity_score": 0.80,
            "vulnerability_index": 0.72,
        },
    )
    assert comm_res.status_code == 200
    assert any(c["name"] == "Dispur Relief Camp" for c in comm_res.json()["incidents"])


def test_full_delivery_workflow_rejection_failure_and_sqlite_persistence(
    isolated_env: Tuple[Settings, Path],
) -> None:
    settings, _ = isolated_env
    store1 = SimulationStateStore(settings)
    app1 = create_app(settings=settings, store=store1)
    client1 = TestClient(app1)

    dash = client1.get("/api/dashboard").json()
    assert len(dash["deliveries"]) >= 2
    p1 = dash["deliveries"][0]
    p2 = dash["deliveries"][1]

    assert client1.post(f"/api/deliveries/{p1['id']}/approve", json={}).status_code == 200
    assert client1.post(f"/api/deliveries/{p1['id']}/approve", json={}).status_code == 409
    assert (
        client1.post(f"/api/deliveries/{p1['id']}/status", json={"status": "DELIVERED"}).status_code
        == 409
    )
    assert (
        client1.post(
            f"/api/deliveries/{p1['id']}/status", json={"status": "DISPATCHED"}
        ).status_code
        == 200
    )
    assert (
        client1.post(
            f"/api/deliveries/{p1['id']}/status", json={"status": "IN_TRANSIT"}
        ).status_code
        == 200
    )
    del_res = client1.post(f"/api/deliveries/{p1['id']}/status", json={"status": "DELIVERED"})
    assert del_res.status_code == 200
    assert len(del_res.json()["milestones"]) == 5

    rej_res = client1.post(
        f"/api/deliveries/{p2['id']}/reject", json={"reason": "Corridor flooded"}
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"

    store2 = SimulationStateStore(settings)
    app2 = create_app(settings=settings, store=store2)
    client2 = TestClient(app2)
    dash2 = client2.get("/api/dashboard").json()
    p1_reloaded = next(d for d in dash2["deliveries"] if d["id"] == p1["id"])
    p2_reloaded = next(d for d in dash2["deliveries"] if d["id"] == p2["id"])
    assert p1_reloaded["status"] == "DELIVERED"
    assert p2_reloaded["status"] == "REJECTED"


@pytest.mark.asyncio
async def test_concurrent_approval_prevents_double_booking(
    isolated_env: Tuple[Settings, Path],
) -> None:
    settings, _ = isolated_env
    store = SimulationStateStore(settings)
    await store.ensure_initialized()
    prop_id = store.deliveries[0].id

    results = await asyncio.gather(
        store.approve_delivery(prop_id),
        store.approve_delivery(prop_id),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    errors = [r for r in results if isinstance(r, Exception)]
    assert len(successes) == 1
    assert len(errors) == 1


def test_websocket_realtime_stream_and_validation_errors(client: TestClient) -> None:
    assert client.get("/api/dashboard").status_code == 200

    with client.websocket_connect("/api/ws") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "connection.established"

        run_res = client.post("/api/simulation/run", json={"refresh_weather": False})
        assert run_res.status_code == 200

        received_types = set()
        for _ in range(25):
            msg = ws.receive_json()
            received_types.add(msg["event_type"])
            if msg["event_type"] == "orchestration.completed":
                break
        assert "agent.progress" in received_types
        assert "orchestration.completed" in received_types

    bad_inc = client.post(
        "/api/incidents",
        json={
            "title": "Bad Coordinates",
            "incident_type": "Flood",
            "location_name": "Nowhere",
            "coordinates": {"lat": 120.0, "lon": 80.0},
            "severity_score": 0.5,
            "affected_population": 100,
        },
    )
    assert bad_inc.status_code == 422


def test_scenario_mutations_failure_recovery_and_rate_limit(client: TestClient) -> None:
    dash = client.get("/api/dashboard").json()
    prop_id = dash["deliveries"][0]["id"]
    wh_id = dash["deliveries"][0]["source_warehouse_id"]

    # Approve then mark FAILED -> releases reserved stock back to available_stock
    assert client.post(f"/api/deliveries/{prop_id}/approve", json={}).status_code == 200
    inv_res = client.get("/api/inventory").json()
    wh_reserved = next(w for w in inv_res["warehouses"] if w["id"] == wh_id)["reserved_stock"][
        "water_liters"
    ]
    assert wh_reserved > 0

    fail_res = client.post(
        f"/api/deliveries/{prop_id}/status",
        json={"status": "FAILED", "note": "Bridge washed out"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == "FAILED"
    inv_after_fail = client.get("/api/inventory").json()
    wh_after = next(w for w in inv_after_fail["warehouses"] if w["id"] == wh_id)
    assert wh_after["reserved_stock"]["water_liters"] == 0

    # Toggle road closure, add closure, toggle breakdown, update weights, reset
    assert (
        client.post(
            "/api/simulation/scenario",
            json={"action": "toggle_road_closure", "target_id": "HZ-02", "active": True},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/simulation/scenario",
            json={
                "action": "add_road_closure",
                "name": "East Canal Closure",
                "coordinates": {"lat": 16.51, "lon": 80.65},
                "radius_km": 1.0,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/simulation/scenario",
            json={"action": "toggle_vehicle_breakdown", "target_id": "VEH-01"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/simulation/scenario",
            json={
                "action": "update_weights",
                "weights": {
                    "severity_weight": 0.5,
                    "vulnerability_weight": 0.2,
                    "population_weight": 0.1,
                    "deficit_weight": 0.2,
                },
            },
        ).status_code
        == 200
    )
    rst = client.post("/api/simulation/reset")
    assert rst.status_code == 200

    # Rate limit triggers HTTP 429 after 30 simulation calls in 60s
    simulation_rate_limiter.reset()
    for _ in range(30):
        assert client.post("/api/simulation/run", json={}).status_code == 200
    assert client.post("/api/simulation/run", json={}).status_code == 429
    simulation_rate_limiter.reset()
