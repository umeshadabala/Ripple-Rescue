"""Security hardening, Firebase Auth RBAC, concurrency, MCP scoping, and orchestrator resilience tests."""

import asyncio
import types
from pathlib import Path
from unittest.mock import patch

import pytest
from backend.app.agents.base import execute_agent_step
from backend.app.core.config import Settings
from backend.app.gcp.firebase_auth import UserRole
from backend.app.main import create_app
from backend.app.models.domain import DeliveryStatus
from backend.app.services.state_store import SimulationStateStore
from fastapi import HTTPException
from fastapi.testclient import TestClient


def test_auth_required_rejects_missing_and_invalid_tokens(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'auth.db'}",
        auth_required=True,
        allow_dev_role_headers=False,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        no_tok = client.get("/api/dashboard")
        assert no_tok.status_code == 401

        empty_bearer = client.get("/api/dashboard", headers={"Authorization": "Bearer   "})
        assert empty_bearer.status_code == 401


def test_firebase_bearer_token_verified_and_expired_rejected(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'fb_auth.db'}",
        auth_required=True,
        firebase_project_id="demo-firebase-proj",
    )
    fake_fb = types.ModuleType("firebase_admin")
    fake_fb._apps = ["default"]  # type: ignore[attr-defined]
    fake_fb.initialize_app = lambda options=None: None  # type: ignore[attr-defined]
    fake_fb_auth = types.ModuleType("firebase_admin.auth")
    expected_jwt = ".".join(["hdr", "ctrl", "42"])

    def _verify(jwt_str: str, check_revoked: bool = False) -> dict[str, str]:
        _ = check_revoked
        if jwt_str == expected_jwt:
            return {"uid": "uid-42", "email": "ctrl@ripple.org", "role": "controller"}
        raise ValueError("Token expired")

    fake_fb_auth.verify_id_token = _verify  # type: ignore[attr-defined]

    app = create_app(settings=settings)
    with patch.dict(
        "sys.modules",
        {"firebase_admin": fake_fb, "firebase_admin.auth": fake_fb_auth},
    ):
        with TestClient(app) as client:
            ok = client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {expected_jwt}"},
            )
            assert ok.status_code == 200
            assert ok.json()["role"] == "controller"
            assert ok.json()["auth_source"] == "firebase-auth"

            expired = client.get(
                "/api/auth/me",
                headers={"Authorization": "Bearer expired.jwt.sample"},
            )
            assert expired.status_code == 401


def test_rbac_backend_enforced_across_roles(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'rbac.db'}",
        auth_required=False,
        allow_dev_role_headers=True,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        # Responder cannot create incidents, adjust warehouses, or approve proposals
        res_inc = client.post(
            "/api/incidents",
            headers={"X-Dev-Role": "responder"},
            json={
                "title": "Blocked Incident",
                "incident_type": "Flood",
                "location_name": "Kochi",
                "region": "Kerala",
                "country": "India",
                "coordinates": {"lat": 9.93, "lon": 76.26},
                "severity_score": 0.7,
                "affected_population": 1000,
            },
        )
        assert res_inc.status_code == 403

        dash = client.get("/api/dashboard", headers={"X-Dev-Role": "responder"}).json()
        prop_id = next(
            d["id"]
            for d in dash["deliveries"]
            if d["status"] == DeliveryStatus.PENDING_APPROVAL.value
        )

        # Warehouse operator can update stock but cannot approve dispatches
        wh_id = dash["warehouses"][0]["id"]
        wh_ok = client.put(
            f"/api/warehouses/{wh_id}/stock",
            headers={"X-Dev-Role": "warehouse_operator"},
            json={"water_liters": 20000, "food_packs": 3000, "medical_kits": 200},
        )
        assert wh_ok.status_code == 200

        wh_approve = client.post(
            f"/api/deliveries/{prop_id}/approve",
            headers={"X-Dev-Role": "warehouse_operator"},
            json={"reason": "Should fail"},
        )
        assert wh_approve.status_code == 403

        # Controller approves, then responder can advance delivery milestones
        ctrl_approve = client.post(
            f"/api/deliveries/{prop_id}/approve",
            headers={"X-Dev-Role": "controller"},
            json={"reason": "Controller signed off"},
        )
        assert ctrl_approve.status_code == 200

        resp_dispatch = client.post(
            f"/api/deliveries/{prop_id}/status",
            headers={"X-Dev-Role": "responder"},
            json={"status": "DISPATCHED", "note": "Departed depot"},
        )
        assert resp_dispatch.status_code == 200
        assert resp_dispatch.json()["status"] == "DISPATCHED"


def test_security_headers_request_id_and_body_size_limit(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'sec.db'}",
        max_request_body_bytes=300,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        health = client.get("/api/health", headers={"X-Request-ID": "REQ-CUSTOM-9"})
        assert health.status_code == 200
        assert health.headers["X-Request-ID"] == "REQ-CUSTOM-9"
        assert health.headers["X-Content-Type-Options"] == "nosniff"
        assert health.headers["X-Frame-Options"] == "DENY"

        oversized = client.post(
            "/api/translate",
            json={"text": "A" * 500, "target_language": "te"},
        )
        assert oversized.status_code == 413


def test_mcp_tool_scoping_and_invocation(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'mcp.db'}")
    app = create_app(settings=settings)
    with TestClient(app) as client:
        resp_tools = client.get("/api/mcp/tools", headers={"X-Dev-Role": "responder"})
        assert resp_tools.status_code == 200
        tool_names = [t["name"] for t in resp_tools.json()]
        assert "get_incident_summary" in tool_names
        assert "check_warehouse_stock" not in tool_names

        denied = client.post(
            "/api/mcp/invoke",
            headers={"X-Dev-Role": "responder"},
            json={"tool_name": "check_warehouse_stock", "arguments": {"warehouse_id": "WH-01"}},
        )
        assert denied.status_code == 403

        allowed = client.post(
            "/api/mcp/invoke",
            headers={"X-Dev-Role": "warehouse_operator"},
            json={"tool_name": "check_warehouse_stock", "arguments": {"warehouse_id": "WH-01"}},
        )
        assert allowed.status_code == 200
        assert allowed.json()["result"]["id"] == "WH-01"

        unknown = client.post(
            "/api/mcp/invoke",
            headers={"X-Dev-Role": UserRole.ADMIN.value},
            json={"tool_name": "drop_all_tables", "arguments": {}},
        )
        assert unknown.status_code == 404


@pytest.mark.asyncio
async def test_concurrent_approve_only_allows_single_winner(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'conc.db'}")
    store = SimulationStateStore(settings)
    dash = await store.get_dashboard()
    pending_id = next(p.id for p in dash.deliveries if p.status == DeliveryStatus.PENDING_APPROVAL)

    results = await asyncio.gather(
        store.approve_delivery(pending_id, actor="ctrl-A"),
        store.approve_delivery(pending_id, actor="ctrl-B"),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, BaseException)]
    conflicts = [r for r in results if isinstance(r, HTTPException) and r.status_code == 409]
    assert len(successes) == 1
    assert len(conflicts) == 1


@pytest.mark.asyncio
async def test_agent_timeout_isolation_and_orchestrator_idempotency(tmp_path: Path) -> None:
    async def _slow_coro() -> tuple[dict[str, int], float, str, str, list[str], list[str], None]:
        await asyncio.sleep(0.2)
        return ({}, 1.0, "src", "ok", [], ["src"], None)

    rep, _evt, payload = await execute_agent_step(
        "AGT-TEST",
        "Slow Agent",
        "STG-TEST",
        "Test timeout isolation",
        {},
        _slow_coro,
        max_retries=0,
        timeout_seconds=0.03,
    )
    assert payload is None
    assert rep.status.value == "FAILED"
    assert "TimeoutError" in rep.errors[0]

    settings = Settings(database_url=f"sqlite:///{tmp_path / 'idem.db'}")
    store = SimulationStateStore(settings)
    await store.ensure_initialized()
    out1 = await store.orchestrator.run(
        scenario_id=store.active_scenario_id,
        emergency_incidents=store.emergency_incidents,
        communities=store.communities,
        warehouses=store.warehouses,
        vehicles=store.vehicles,
        hazards=store.hazards,
        weights=store.weights,
        idempotency_key="IDEM-KEY-42",
    )
    out2 = await store.orchestrator.run(
        scenario_id=store.active_scenario_id,
        emergency_incidents=store.emergency_incidents,
        communities=store.communities,
        warehouses=store.warehouses,
        vehicles=store.vehicles,
        hazards=store.hazards,
        weights=store.weights,
        idempotency_key="IDEM-KEY-42",
    )
    assert out1.run_trace.run_id == out2.run_trace.run_id


def test_audit_logs_pagination_endpoint(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'aud.db'}")
    app = create_app(settings=settings)
    with TestClient(app) as client:
        client.post("/api/simulation/run", json={"refresh_weather": False})
        client.post("/api/simulation/run", json={"refresh_weather": False})
        res = client.get("/api/audit-logs?limit=2&offset=0")
        assert res.status_code == 200
        body = res.json()
        assert len(body["items"]) == 2
        assert body["total"] >= 2
        assert body["limit"] == 2
