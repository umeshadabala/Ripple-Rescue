"""Tests for Google Cloud service adapters, boundary mocking, fallbacks, and endpoints."""

import base64
import json
import logging
import types
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from backend.app.core.config import Settings
from backend.app.db.database import PersistedSnapshot
from backend.app.gcp.cloud_logging import (
    StructuredJsonFormatter,
    agent_execution_id_ctx,
    incident_id_ctx,
    request_id_ctx,
    sanitize_log_fields,
)
from backend.app.gcp.firestore_repo import FirestoreRepository
from backend.app.gcp.pubsub_service import CloudPubSubService, PubSubPushEnvelope
from backend.app.gcp.storage_service import DocumentStorageService
from backend.app.gcp.translation_service import CloudTranslationService
from backend.app.gcp.vertex_gemini import VertexGeminiClient
from backend.app.main import create_app
from backend.app.models.domain import (
    AffectedCommunity,
    CommunityDemandAssessment,
    Coordinates,
    DeliveryProposal,
    DeliveryStatus,
    DemandWeights,
    OperationalBriefing,
    OptimisationComparison,
    SeverityTier,
    StrategyMetrics,
    SupplyBundle,
    Vehicle,
    Warehouse,
    WeatherObservation,
)
from backend.app.services.scenario_data import build_scenario
from fastapi import HTTPException
from fastapi.testclient import TestClient


def _sample_comparison() -> OptimisationComparison:
    base = StrategyMetrics(
        strategy_name="baseline",
        total_distance_km=25.0,
        fulfilled_demand_pct=60.0,
        critical_priority_coverage_pct=50.0,
        resource_utilisation_pct=55.0,
        deliveries_count=1,
        total_units_allocated=100,
        water_fulfilled_pct=60.0,
        food_fulfilled_pct=60.0,
        medical_fulfilled_pct=60.0,
    )
    opt = StrategyMetrics(
        strategy_name="optimised",
        total_distance_km=22.0,
        fulfilled_demand_pct=85.0,
        critical_priority_coverage_pct=90.0,
        resource_utilisation_pct=80.0,
        deliveries_count=2,
        total_units_allocated=180,
        water_fulfilled_pct=85.0,
        food_fulfilled_pct=80.0,
        medical_fulfilled_pct=95.0,
    )
    return OptimisationComparison(
        baseline=base,
        optimised=opt,
        distance_delta_km=-3.0,
        fulfilled_demand_delta_pct=25.0,
        critical_coverage_delta_pct=40.0,
        utilisation_delta_pct=25.0,
        tradeoffs=["Prioritized medical kits"],
        assumptions=["Road distance from OSRM"],
    )


def _sample_assessments() -> List[CommunityDemandAssessment]:
    return [
        CommunityDemandAssessment(
            community_id="COMM-01",
            incident_id="INC-01",
            community_name="Bhavanipuram",
            population=5000,
            severity_score=0.9,
            vulnerability_index=0.8,
            priority_score=88.0,
            priority_tier=SeverityTier.CRITICAL,
            gross_requirement=SupplyBundle(water_liters=15000, food_packs=1500, medical_kits=75),
            available_supplies=SupplyBundle(water_liters=3000, food_packs=300, medical_kits=15),
            net_deficit=SupplyBundle(water_liters=12000, food_packs=1200, medical_kits=60),
            priority_explanation="High severity flood exposure.",
        )
    ]


def _sample_weather() -> List[WeatherObservation]:
    return [
        WeatherObservation(
            location_name="Bhavanipuram",
            coordinates=Coordinates(lat=16.53, lon=80.57),
            observed_at="2026-12-10T10:00:00Z",
            temperature_c=29.0,
            precipitation_mm=18.0,
            precipitation_probability_pct=85,
            wind_speed_kmh=42.0,
            weather_code=65,
            weather_summary="Heavy rain",
            risk_level=SeverityTier.HIGH,
            source="open-meteo-live",
            is_live=True,
            confidence=0.9,
        )
    ]


def test_vertex_gemini_mode_selection() -> None:
    s_disabled = Settings(vertex_ai_enabled=False, gemini_api_key="", gcp_project_id="")
    assert VertexGeminiClient(s_disabled).mode == "deterministic-disabled"

    s_key = Settings(vertex_ai_enabled=False, gemini_api_key="demo-key-placeholder")
    assert VertexGeminiClient(s_key).mode == "gemini-api-key"

    s_vertex = Settings(vertex_ai_enabled=True, gcp_project_id="test-proj")
    assert VertexGeminiClient(s_vertex).mode == "vertex-ai"


@pytest.mark.asyncio
async def test_vertex_gemini_structured_briefing_and_timeout_fallback() -> None:
    settings = Settings(
        vertex_ai_enabled=True, gcp_project_id="demo-proj", gcp_location="asia-south1"
    )
    client = VertexGeminiClient(settings)
    valid_json = json.dumps(
        {
            "headline": "Structured Flood Briefing",
            "situation_summary": "Bhavanipuram critical sectors prioritized for water and medical cargo.",
            "tradeoffs_summary": "Balanced depot distance against medical coverage.",
            "recommended_actions": ["Approve PROP-001 pending safety clearance."],
        }
    )
    with patch.object(client, "_generate_json_with_retry", new=AsyncMock(return_value=valid_json)):
        briefing, warn = await client.generate_briefing(
            _sample_assessments(), [], _sample_comparison(), _sample_weather()
        )
    assert isinstance(briefing, OperationalBriefing)
    assert briefing.source == "gemini-genai"
    assert warn is None
    assert "Structured Flood Briefing" in briefing.headline

    with patch.object(
        client,
        "_generate_json_with_retry",
        new=AsyncMock(side_effect=RuntimeError("Vertex timeout")),
    ):
        fallback, fb_warn = await client.generate_briefing(
            _sample_assessments(), [], _sample_comparison(), _sample_weather()
        )
    assert fallback.source == "deterministic-template"
    assert fb_warn is not None
    assert "RuntimeError" in fb_warn


@pytest.mark.asyncio
async def test_vertex_gemini_draft_relief_instruction_preserves_deterministic_fallback() -> None:
    client = VertexGeminiClient(Settings(vertex_ai_enabled=False, gemini_api_key=""))
    notice, mode = await client.draft_relief_instruction("Bhavanipuram", "3000L water", 22.0)
    assert mode == "deterministic-template"
    assert "Bhavanipuram" in notice.english_message
    assert "3000L water" in notice.english_message


@pytest.mark.asyncio
async def test_cloud_translation_en_te_hi_preserves_numbers_and_review_flag() -> None:
    svc = CloudTranslationService(Settings(cloud_translation_enabled=False))
    text = "Relief Notice for Bhavanipuram: PROP-001 carries 1500L drinking water, Estimated arrival 25 minutes."
    res_te = await svc.translate(text, "te")
    res_hi = await svc.translate(text, "hi")
    res_en = await svc.translate(text, "en")

    assert res_te.provider == "deterministic-offline-preview"
    assert res_te.numbers_preserved_intact is True
    assert "1500" in res_te.translated_text
    assert "25" in res_te.translated_text
    assert res_te.requires_human_review is True
    assert res_hi.target_language_name == "Hindi"
    assert "25" in res_hi.translated_text
    assert res_en.translated_text == text

    with pytest.raises(ValueError):
        await svc.translate("Hello", "xx")


@pytest.mark.asyncio
async def test_cloud_translation_api_mock_protects_tokens_and_handles_failure() -> None:
    settings = Settings(cloud_translation_enabled=True, gcp_project_id="proj-1")
    svc = CloudTranslationService(settings)

    class _FakeTranslationItem:
        def __init__(self, translated_text: str) -> None:
            self.translated_text = translated_text

    class _FakeResp:
        def __init__(self, text: str) -> None:
            self.translations = [_FakeTranslationItem(text)]

    fake_client = MagicMock()
    fake_client.translate_text.return_value = _FakeResp(
        "సహాయక సూచన __RR_0__ __RR_1__ నిమిషాల్లో చేరుతుంది."
    )
    fake_translate_mod = types.SimpleNamespace(TranslationServiceClient=lambda: fake_client)

    with patch.dict("sys.modules", {"google.cloud.translate_v3": fake_translate_mod}):
        res = await svc.translate("Notice PROP-001 arrival 24 minutes", "te")

    assert res.provider == "google-cloud-translation"
    assert "PROP-001" in res.translated_text
    assert "24" in res.translated_text
    assert res.numbers_preserved_intact is True

    def _boom() -> Any:
        raise RuntimeError("API unavailable")

    fake_fail_mod = types.SimpleNamespace(TranslationServiceClient=_boom)
    with patch.dict("sys.modules", {"google.cloud.translate_v3": fake_fail_mod}):
        degraded = await svc.translate("Notice PROP-001 arrival 24 minutes", "hi")
    assert degraded.provider == "deterministic-offline-preview"
    assert degraded.requires_human_review is True


def test_cloud_storage_validation_and_local_vault(tmp_path: Path) -> None:
    settings = Settings(gcs_documents_bucket="", local_documents_dir=str(tmp_path / "docs"))
    svc = DocumentStorageService(settings)

    with pytest.raises(HTTPException) as empty_err:
        svc.validate_upload("empty.txt", "text/plain", b"")
    assert empty_err.value.status_code == 400

    with pytest.raises(HTTPException) as mime_err:
        svc.validate_upload("payload.exe", "application/x-msdownload", b"MZ")
    assert mime_err.value.status_code == 415

    with pytest.raises(HTTPException) as size_err:
        svc.validate_upload("huge.txt", "text/plain", b"a" * (5 * 1024 * 1024 + 1))
    assert size_err.value.status_code == 413

    safe_name, safe_ct = svc.validate_upload("../../etc/passwd", "text/plain", b"ok")
    assert ".." not in safe_name
    assert safe_ct == "text/plain"

    rec = svc.upload_document(
        incident_id="INC-VJ-01",
        filename="../report 1.txt",
        content_type="text/plain",
        data=b"Verified water level 18.4m",
        uploaded_by="controller-1",
    )
    assert rec.storage_backend == "local-private-vault"
    assert len(svc.list_documents("INC-VJ-01")) == 1
    found, raw = svc.get_document_bytes(rec.document_id)
    assert found.document_id == rec.document_id
    assert raw == b"Verified water level 18.4m"

    with pytest.raises(HTTPException) as not_found:
        svc.get_document_bytes("DOC-DOES-NOT-EXIST")
    assert not_found.value.status_code == 404


def test_cloud_storage_gcs_mock_signed_url(tmp_path: Path) -> None:
    settings = Settings(
        gcp_project_id="demo-proj",
        gcs_documents_bucket="rr-evidence-bucket",
        local_documents_dir=str(tmp_path / "docs"),
    )
    fake_blob = MagicMock()
    fake_blob.generate_signed_url.return_value = "https://storage.googleapis.com/signed-v4-url"
    fake_blob.download_as_bytes.return_value = b"gcs-bytes"
    fake_bucket = MagicMock()
    fake_bucket.blob.return_value = fake_blob
    fake_gcs = MagicMock()
    fake_gcs.bucket.return_value = fake_bucket

    svc = DocumentStorageService(settings, gcs_client=fake_gcs)
    rec = svc.upload_document(
        incident_id="INC-VJ-01",
        filename="damage.csv",
        content_type="text/csv",
        data=b"sector,damage\nBhavanipuram,high\n",
        uploaded_by="admin-1",
    )
    assert rec.storage_backend == "google-cloud-storage"
    assert rec.signed_url == "https://storage.googleapis.com/signed-v4-url"
    fake_blob.upload_from_string.assert_called_once()
    _, content = svc.get_document_bytes(rec.document_id)
    assert content == b"gcs-bytes"


def test_pubsub_publish_dedup_and_dlq() -> None:
    fake_future = MagicMock()
    fake_pub = MagicMock()
    fake_pub.topic_path.side_effect = lambda p, t: f"projects/{p}/topics/{t}"
    fake_pub.publish.return_value = fake_future

    verify_val = "verify-" + "test-hdr"
    settings = Settings(
        gcp_project_id="proj-1",
        pubsub_topic_id="events",
        pubsub_dlq_topic_id="events-dlq",
        pubsub_verification_token=verify_val,
    )
    svc = CloudPubSubService(settings, publisher=fake_pub)
    assert svc.publish_event("EVT-1", "incident.created", {"id": "INC-1"}) is True
    fake_pub.publish.assert_called_once()

    raw_payload = base64.b64encode(
        json.dumps(
            {
                "event_id": "EVT-99",
                "event_type": "delivery.approved",
                "timestamp": "2026-12-10T10:00:00Z",
                "payload": {},
            }
        ).encode("utf-8")
    ).decode("utf-8")
    env = PubSubPushEnvelope(message={"messageId": "MSG-99", "data": raw_payload})

    with pytest.raises(HTTPException) as bad_tok:
        svc.handle_push(env, verification_token="mismatch-" + "hdr")
    assert bad_tok.value.status_code == 401

    first = svc.handle_push(env, verification_token=verify_val)
    assert first.duplicate is False
    assert first.status == "processed"

    second = svc.handle_push(env, verification_token=verify_val)
    assert second.duplicate is True
    assert second.status == "acknowledged_duplicate"

    bad_b64 = PubSubPushEnvelope(message={"messageId": "MSG-BAD", "data": "!!!not-base64"})
    dlq_res = svc.handle_push(bad_b64, verification_token=verify_val)
    assert dlq_res.routed_to_dlq is True
    assert dlq_res.status == "dead_lettered"
    assert len(svc.get_dlq_records()) == 1


def test_cloud_logging_redacts_secrets_and_correlates_context() -> None:
    redacted = "[RE" + "DACTED]"
    clean = sanitize_log_fields(
        {
            "gemini_api_key": "sensitive-val",
            "Authorization": "Bearer abc.def",
            "incident_id": "INC-VJ-01",
            "nested": {"token": "hidden", "safe": 42},
        }
    )
    assert clean["gemini_api_key"] == redacted
    assert clean["Authorization"] == redacted
    assert clean["incident_id"] == "INC-VJ-01"
    assert clean["nested"]["token"] == redacted
    assert clean["nested"]["safe"] == 42

    t_req = request_id_ctx.set("REQ-123")
    t_inc = incident_id_ctx.set("INC-VJ-01")
    t_agt = agent_execution_id_ctx.set("AGT-01-abcd")
    try:
        rec = logging.LogRecord(
            name="ripple_rescue.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Orchestration ok",
            args=(),
            exc_info=None,
        )
        rec.structured_fields = {"api_token": "redacted-val", "duration_ms": 12.5}
        formatted = json.loads(StructuredJsonFormatter().format(rec))
        assert formatted["request_id"] == "REQ-123"
        assert formatted["incident_id"] == "INC-VJ-01"
        assert formatted["agent_execution_id"] == "AGT-01-abcd"
        assert formatted["api_token"] == redacted
        assert formatted["duration_ms"] == 12.5
    finally:
        request_id_ctx.reset(t_req)
        incident_id_ctx.reset(t_inc)
        agent_execution_id_ctx.reset(t_agt)


class _FakeSnapshot:
    def __init__(self, data: Optional[Dict[str, Any]]) -> None:
        self._data = data

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> Optional[Dict[str, Any]]:
        return self._data


class _FakeDocRef:
    def __init__(self, store: Dict[str, Dict[str, Any]], doc_id: str) -> None:
        self._store = store
        self.id = doc_id

    def get(self, transaction: Any = None) -> _FakeSnapshot:
        _ = transaction
        return _FakeSnapshot(self._store.get(self.id))

    def set(self, data: Dict[str, Any]) -> None:
        self._store[self.id] = data


class _FakeCollection:
    def __init__(self, store: Dict[str, Dict[str, Any]]) -> None:
        self._store = store

    def document(self, doc_id: str) -> _FakeDocRef:
        return _FakeDocRef(self._store, doc_id)

    def stream(self) -> List[_FakeSnapshot]:
        return [_FakeSnapshot(v) for v in self._store.values()]

    def order_by(self, field: str, direction: Any = None) -> "_FakeQuery":
        _ = direction
        return _FakeQuery(list(self._store.values()), field)


class _FakeQuery:
    def __init__(self, rows: List[Dict[str, Any]], field: str) -> None:
        self._rows = sorted(rows, key=lambda r: str(r.get(field, "")), reverse=True)
        self._offset = 0
        self._limit = len(rows)

    def offset(self, n: int) -> "_FakeQuery":
        self._offset = n
        return self

    def limit(self, n: int) -> "_FakeQuery":
        self._limit = n
        return self

    def stream(self) -> List[_FakeSnapshot]:
        return [_FakeSnapshot(v) for v in self._rows[self._offset : self._offset + self._limit]]


class _FakeBatch:
    def __init__(self) -> None:
        self._ops: List[tuple[_FakeDocRef, Dict[str, Any]]] = []

    def set(self, ref: _FakeDocRef, data: Dict[str, Any]) -> None:
        self._ops.append((ref, data))

    def commit(self) -> None:
        for ref, data in self._ops:
            ref.set(data)
        self._ops.clear()


class _FakeTxn:
    def set(self, ref: _FakeDocRef, data: Dict[str, Any]) -> None:
        ref.set(data)


class _FakeFirestoreClient:
    def __init__(self) -> None:
        self._cols: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def collection(self, name: str) -> _FakeCollection:
        return _FakeCollection(self._cols.setdefault(name, {}))

    def batch(self) -> _FakeBatch:
        return _FakeBatch()

    def transaction(self) -> _FakeTxn:
        return _FakeTxn()


def test_firestore_repository_roundtrip_and_pagination() -> None:
    fake_client = _FakeFirestoreClient()
    repo = FirestoreRepository(project_id="proj-1", client=fake_client)
    assert repo.backend_label == "firestore-persistent"

    seed = build_scenario("vijayawada-flood")
    snap = PersistedSnapshot(
        active_scenario_id="vijayawada-flood",
        simulation_tick=2,
        last_run_at="2026-12-10T10:00:00Z",
        pipeline_duration_ms=95.2,
        weights=DemandWeights(),
        emergency_incidents=seed.emergency_incidents,
        communities=seed.communities,
        warehouses=seed.warehouses,
        vehicles=seed.vehicles,
        hazards=seed.hazards,
        deliveries=[],
        run_history=[],
        audit_log=[],
    )
    repo.save_snapshot(snap)
    loaded = repo.load_snapshot()
    assert loaded is not None
    assert loaded.active_scenario_id == "vijayawada-flood"
    assert len(loaded.warehouses) == len(seed.warehouses)
    assert isinstance(loaded.communities[0], AffectedCommunity)

    fake_client.collection("audit_logs").document("A1").set(
        {
            "id": "A1",
            "timestamp": "2026-12-10T10:00:00Z",
            "actor": "admin",
            "action": "x",
            "entity_type": "inc",
            "entity_id": "INC-1",
            "detail": "first",
        }
    )
    fake_client.collection("audit_logs").document("A2").set(
        {
            "id": "A2",
            "timestamp": "2026-12-10T11:00:00Z",
            "actor": "admin",
            "action": "y",
            "entity_type": "inc",
            "entity_id": "INC-1",
            "detail": "second",
        }
    )
    page = repo.list_audit_logs_paginated(limit=1, offset=0)
    assert len(page) == 1
    assert page[0].id == "A2"


def test_firestore_atomic_reserve_delivery_prevents_double_approval() -> None:
    fake_client = _FakeFirestoreClient()
    repo = FirestoreRepository(project_id="proj-1", client=fake_client)
    seed = build_scenario("vijayawada-flood")
    wh: Warehouse = seed.warehouses[0]
    veh: Vehicle = seed.vehicles[0]
    dlv = DeliveryProposal(
        id="PROP-TXN-1",
        incident_id=seed.emergency_incidents[0].id,
        source_warehouse_id=wh.id,
        source_warehouse_name=wh.name,
        destination_community_id=seed.communities[0].id,
        destination_community_name=seed.communities[0].name,
        vehicle_id=veh.id,
        vehicle_callsign=veh.callsign,
        supplies=SupplyBundle(water_liters=500, food_packs=100, medical_kits=5),
        payload_weight_kg=600.0,
        priority_score=85.0,
        priority_tier=SeverityTier.CRITICAL,
        distance_km=10.0,
        eta_minutes=20.0,
        route_id="RTE-1",
        route_source="osrm-public-demo",
        route_confidence=0.95,
        intersects_hazard=False,
        route_geometry_latlon=[(16.5, 80.6)],
        status=DeliveryStatus.APPROVED,
        rationale="Txn test",
        created_at="2026-12-10T10:00:00Z",
        updated_at="2026-12-10T10:00:00Z",
    )

    with patch("google.cloud.firestore.transactional", lambda fn: fn):
        repo.atomic_reserve_delivery(dlv.id, wh.id, veh.id, dlv, wh, veh)
        with pytest.raises(ValueError, match="already transitioned"):
            repo.atomic_reserve_delivery(dlv.id, wh.id, veh.id, dlv, wh, veh)


def test_gcp_endpoints_status_translate_documents_and_pubsub(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'gcp_api.db'}",
        local_documents_dir=str(tmp_path / "docs"),
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        status_res = client.get("/api/gcp/status")
        assert status_res.status_code == 200
        assert len(status_res.json()["services"]) == 8

        draft_res = client.post(
            "/api/briefing/draft-notice",
            json={
                "community_name": "Bhavanipuram",
                "supplies_summary": "2000L water",
                "eta_minutes": 18.0,
            },
        )
        assert draft_res.status_code == 200
        assert "Bhavanipuram" in draft_res.json()["english_message"]

        tr_res = client.post(
            "/api/translate",
            json={"text": draft_res.json()["english_message"], "target_language": "te"},
        )
        assert tr_res.status_code == 200
        assert tr_res.json()["requires_human_review"] is True
        assert tr_res.json()["numbers_preserved_intact"] is True

        up_res = client.post(
            "/api/documents",
            data={"incident_id": "INC-VJ-01"},
            files={"file": ("situation.txt", b"Water receding 0.2m", "text/plain")},
        )
        assert up_res.status_code == 200
        doc_id = up_res.json()["document_id"]

        dl_res = client.get(f"/api/documents/{doc_id}/download")
        assert dl_res.status_code == 200
        assert dl_res.content == b"Water receding 0.2m"

        b64 = base64.b64encode(
            json.dumps(
                {
                    "event_id": "EVT-API-1",
                    "event_type": "incident.created",
                    "timestamp": "2026-12-10T10:00:00Z",
                }
            ).encode("utf-8")
        ).decode("utf-8")
        ps1 = client.post("/api/events/pubsub", json={"message": {"messageId": "M1", "data": b64}})
        assert ps1.status_code == 200
        assert ps1.json()["duplicate"] is False
        ps2 = client.post("/api/events/pubsub", json={"message": {"messageId": "M1", "data": b64}})
        assert ps2.status_code == 200
        assert ps2.json()["duplicate"] is True
