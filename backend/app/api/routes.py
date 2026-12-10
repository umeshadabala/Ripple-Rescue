"""FastAPI API routes, RBAC enforcement, GCP integrations, and WebSocket event stream."""

import asyncio
from datetime import datetime, timezone
from typing import List, Optional, cast

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)

from backend.app.core.config import Settings, get_settings
from backend.app.core.rate_limiter import enforce_simulation_rate_limit
from backend.app.gcp.firebase_auth import (
    AuthenticatedUser,
    UserRole,
    get_current_user,
    require_roles,
)
from backend.app.gcp.pubsub_service import (
    CloudPubSubService,
    PubSubProcessResult,
    PubSubPushEnvelope,
)
from backend.app.gcp.storage_service import DocumentStorageService, IncidentDocumentRecord
from backend.app.gcp.translation_service import CloudTranslationService
from backend.app.gcp.vertex_gemini import VertexGeminiClient
from backend.app.mcp_server import (
    MCPToolDefinition,
    MCPToolInvocationRequest,
    MCPToolInvocationResponse,
    RippleRescueMCPServer,
)
from backend.app.models.api import (
    AgentsResponse,
    AuditLogsPageResponse,
    AuthUserResponse,
    CreateCommunityRequest,
    CreateIncidentRequest,
    CreateVehicleRequest,
    CreateWarehouseRequest,
    DashboardResponse,
    DeliveriesResponse,
    DeliveryDecisionRequest,
    DeliveryStatusUpdateRequest,
    DocumentsListResponse,
    DraftNoticeRequest,
    DraftNoticeResponse,
    ErrorResponse,
    EventsHistoryResponse,
    FleetResponse,
    GCPServiceStatusItem,
    GCPStatusResponse,
    GeocodeSearchResponse,
    HealthResponse,
    IncidentsResponse,
    InventoryResponse,
    RoutesResponse,
    ScenarioSwitchRequest,
    ScenarioUpdateRequest,
    SimulationRunRequest,
    TranslateRequest,
    TranslateResponse,
    UpdateIncidentRequest,
    UpdateWarehouseStockRequest,
    WeatherResponse,
)
from backend.app.models.domain import DeliveryProposal, ScenarioSummary
from backend.app.services.scenario_data import list_scenarios
from backend.app.services.state_store import SimulationStateStore

router = APIRouter(prefix="/api", tags=["ripple-rescue"])


def get_store(request: Request) -> SimulationStateStore:
    """Retrieve the application-scoped SimulationStateStore."""
    return cast(SimulationStateStore, request.app.state.store)


def get_app_settings(request: Request) -> Settings:
    if hasattr(request.app.state, "settings"):
        return cast(Settings, request.app.state.settings)
    return get_settings()


def get_vertex_client(request: Request) -> VertexGeminiClient:
    return cast(VertexGeminiClient, request.app.state.vertex_gemini)


def get_translator(request: Request) -> CloudTranslationService:
    return cast(CloudTranslationService, request.app.state.translation_service)


def get_storage(request: Request) -> DocumentStorageService:
    return cast(DocumentStorageService, request.app.state.document_storage)


def get_pubsub(request: Request) -> CloudPubSubService:
    return cast(CloudPubSubService, request.app.state.pubsub_service)


def get_mcp(request: Request) -> RippleRescueMCPServer:
    return cast(RippleRescueMCPServer, request.app.state.mcp_server)


@router.get("/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    settings: Settings = Depends(get_app_settings),
) -> HealthResponse:
    """Return service health, DB backend, and configuration status without secrets."""
    store: SimulationStateStore = request.app.state.store
    backend_label = store.db.backend_label
    if backend_label == "firestore-persistent":
        notice = "Google Cloud Firestore persistent database active."
    elif backend_label == "postgresql-persistent":
        notice = "Managed PostgreSQL persistence active."
    else:
        notice = (
            "SQLite local persistence enabled (configure GCP_PROJECT_ID for Firestore "
            "or DATABASE_URL for managed PostgreSQL in production)."
        )
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version="2.0.0",
        gemini_configured=bool((settings.gemini_api_key or "").strip())
        or settings.vertex_ai_enabled,
        database_backend=backend_label,
        active_scenario_id=store.active_scenario_id,
        simulation_tick=store.simulation_tick,
        persistence_notice=notice,
    )


@router.get("/auth/me", response_model=AuthUserResponse)
async def get_auth_me(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_app_settings),
) -> AuthUserResponse:
    """Inspect current resolved identity, RBAC role, and enforcement mode."""
    return AuthUserResponse(
        uid=user.uid,
        email=user.email,
        role=user.role,
        auth_source=user.auth_source,
        auth_required=settings.auth_required,
        allow_dev_role_headers=settings.allow_dev_role_headers,
    )


@router.get("/gcp/status", response_model=GCPStatusResponse)
async def get_gcp_status(
    request: Request,
    settings: Settings = Depends(get_app_settings),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> GCPStatusResponse:
    """Return honest configuration/fallback status for all Google Cloud services."""
    store = get_store(request)
    vertex = get_vertex_client(request)
    translator = get_translator(request)
    storage = get_storage(request)
    pubsub = get_pubsub(request)
    project_set = bool((settings.gcp_project_id or "").strip())

    services = [
        GCPServiceStatusItem(
            service="Vertex AI / Gemini",
            status="configured" if vertex.mode != "deterministic-disabled" else "fallback-active",
            mode=vertex.mode,
            details="Structured JSON operational briefings & relief notices with deterministic fallback.",
        ),
        GCPServiceStatusItem(
            service="Cloud Firestore",
            status="configured"
            if store.db.backend_label == "firestore-persistent"
            else "fallback-active",
            mode=store.db.backend_label,
            details="Transactional reservations and persistent domain snapshots (firestore.rules authored).",
        ),
        GCPServiceStatusItem(
            service="Cloud Storage",
            status="configured" if storage.use_gcs else "fallback-active",
            mode="gcs-private-bucket" if storage.use_gcs else "local-private-vault",
            details="Incident evidence upload with MIME/size validation & V4 signed URLs.",
        ),
        GCPServiceStatusItem(
            service="Cloud Logging",
            status="configured" if settings.cloud_logging_enabled else "local-structured-json",
            mode="google-cloud-logging"
            if settings.cloud_logging_enabled
            else "stdout-structured-json",
            details="Correlated X-Request-ID, incident_id, and agent_execution_id structured traces.",
        ),
        GCPServiceStatusItem(
            service="Cloud Translation",
            status="configured" if translator.enabled else "fallback-active",
            mode="cloud-translate-v3" if translator.enabled else "offline-multilingual-glossary",
            details="EN/TE/HI emergency relief notice translation preserving numbers & human review flag.",
        ),
        GCPServiceStatusItem(
            service="Firebase Authentication & RBAC",
            status="enforced" if settings.auth_required else "dev-role-header-mode",
            mode="firebase-id-token" if settings.auth_required else "rbac-with-dev-fallback",
            details="4-role backend authorization: admin, controller, warehouse_operator, responder.",
        ),
        GCPServiceStatusItem(
            service="Cloud Pub/Sub",
            status="configured" if pubsub.enabled else "fallback-active",
            mode="gcp-pubsub" if pubsub.enabled else "in-memory-event-bus-only",
            details="Typed domain event publishing + push receiver with idempotency & DLQ.",
        ),
        GCPServiceStatusItem(
            service="Cloud Run",
            status="ready-config",
            mode="single-container-fastapi-spa",
            details=f"Target region {settings.gcp_location}; binds 0.0.0.0:$PORT with /api/health.",
        ),
    ]
    return GCPStatusResponse(
        project_id_configured=project_set,
        persistence_backend=store.db.backend_label,
        services=services,
    )


@router.get("/geocode", response_model=GeocodeSearchResponse)
async def geocode_location(
    q: str = Query(..., min_length=2, max_length=120, description="City, district, or place name."),
    limit: int = Query(default=5, ge=1, le=10),
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> GeocodeSearchResponse:
    """Search global locations via public geocoding providers."""
    return await store.search_locations(q, limit=limit)


@router.get("/scenarios", response_model=List[ScenarioSummary])
async def get_scenarios(
    _user: AuthenticatedUser = Depends(get_current_user),
) -> List[ScenarioSummary]:
    """List selectable multi-location demonstration scenarios."""
    return list_scenarios()


@router.post(
    "/scenarios/switch",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
)
async def switch_scenario(
    payload: ScenarioSwitchRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Switch active region/scenario without restarting the server."""
    return await store.switch_scenario(payload.scenario_id)


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> DashboardResponse:
    """Return full consolidated multi-location operational dashboard state."""
    return await store.get_dashboard()


@router.get("/incidents", response_model=IncidentsResponse)
async def get_incidents(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> IncidentsResponse:
    """Return emergency incidents, exposure assessments, affected communities, and demand rankings."""
    return await store.get_incidents()


@router.post(
    "/incidents",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
)
async def create_incident(
    payload: CreateIncidentRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Create a new emergency incident (with optional initial community) at any global coordinates."""
    return await store.create_incident(payload)


@router.patch(
    "/incidents/{incident_id}",
    response_model=DashboardResponse,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER))],
    responses={404: {"model": ErrorResponse}},
)
async def update_incident(
    incident_id: str,
    payload: UpdateIncidentRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Update incident severity, population, or lifecycle status and recalculate."""
    return await store.update_incident(incident_id, payload)


@router.post(
    "/communities",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
    responses={404: {"model": ErrorResponse}},
)
async def create_community(
    payload: CreateCommunityRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Add an affected community linked to an existing incident."""
    return await store.create_community(payload)


@router.get("/inventory", response_model=InventoryResponse)
async def get_inventory(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> InventoryResponse:
    """Return warehouse stock, reservations, dispatches, and aggregate shortages."""
    return await store.get_inventory()


@router.post(
    "/warehouses",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER, UserRole.WAREHOUSE_OPERATOR)),
    ],
)
async def create_warehouse(
    payload: CreateWarehouseRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Register a new relief supply warehouse at any coordinates."""
    return await store.create_warehouse(payload)


@router.put(
    "/warehouses/{warehouse_id}/stock",
    response_model=DashboardResponse,
    dependencies=[
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER, UserRole.WAREHOUSE_OPERATOR))
    ],
    responses={404: {"model": ErrorResponse}},
)
async def update_warehouse_stock(
    warehouse_id: str,
    payload: UpdateWarehouseStockRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Update available stock at a warehouse and recalculate allocation."""
    return await store.update_warehouse_stock(warehouse_id, payload)


@router.get("/fleet", response_model=FleetResponse)
async def get_fleet(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> FleetResponse:
    """Return vehicle fleet status, capacity, and active delivery assignments."""
    return await store.get_fleet()


@router.post(
    "/vehicles",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER, UserRole.WAREHOUSE_OPERATOR)),
    ],
    responses={404: {"model": ErrorResponse}},
)
async def create_vehicle(
    payload: CreateVehicleRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Register a new response vehicle assigned to an existing warehouse."""
    return await store.create_vehicle(payload)


@router.get("/agents", response_model=AgentsResponse)
async def get_agents(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> AgentsResponse:
    """Return 9 specialist agent reports, execution trace history, and briefing."""
    return await store.get_agents()


@router.get("/weather", response_model=WeatherResponse)
async def get_weather(
    refresh: bool = Query(default=False, description="Force bypass of weather TTL cache."),
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> WeatherResponse:
    """Return cached or refreshed weather intelligence observations."""
    return await store.get_weather(refresh=refresh)


@router.get("/deliveries", response_model=DeliveriesResponse)
async def get_deliveries(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> DeliveriesResponse:
    """Return delivery proposals and baseline vs optimised comparison."""
    return await store.get_deliveries()


@router.get("/routes", response_model=RoutesResponse)
async def get_routes(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> RoutesResponse:
    """Return evaluated corridors and active simulated hazard/road closure zones."""
    return await store.get_routes()


@router.get("/events/history", response_model=EventsHistoryResponse)
async def get_events_history(
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> EventsHistoryResponse:
    """Return recent sequenced real-time events for replay or diagnostics."""
    return await store.get_events_history()


@router.get("/audit-logs", response_model=AuditLogsPageResponse)
async def get_audit_logs_paginated(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    store: SimulationStateStore = Depends(get_store),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> AuditLogsPageResponse:
    """Return paginated audit log entries ordered newest-first."""
    return await store.get_audit_logs_paginated(limit=limit, offset=offset)


@router.post(
    "/simulation/run",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
    responses={429: {"model": ErrorResponse}},
)
async def run_simulation(
    payload: SimulationRunRequest = SimulationRunRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Trigger full 9-agent EmergencyOrchestrator pipeline and recalculate proposals."""
    return await store.run_simulation(
        weights=payload.weights,
        refresh_weather=payload.refresh_weather,
        triggered_by=payload.triggered_by,
    )


@router.post(
    "/simulation/scenario",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def update_scenario(
    payload: ScenarioUpdateRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Mutate scenario parameters (road closures, vehicle breakdown, demand weights) and recalculate."""
    return await store.apply_scenario_update(payload)


@router.post(
    "/simulation/reset",
    response_model=DashboardResponse,
    dependencies=[
        Depends(enforce_simulation_rate_limit),
        Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER)),
    ],
)
async def reset_simulation(
    store: SimulationStateStore = Depends(get_store),
) -> DashboardResponse:
    """Reset the active scenario to its baseline seed state."""
    return await store.reset_scenario()


@router.post(
    "/deliveries/{delivery_id}/approve",
    response_model=DeliveryProposal,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER))],
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def approve_delivery(
    delivery_id: str,
    payload: DeliveryDecisionRequest = DeliveryDecisionRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Approve a pending delivery proposal and atomically reserve warehouse stock and vehicle."""
    return await store.approve_delivery(delivery_id, actor=payload.actor, note=payload.reason)


@router.post(
    "/deliveries/{delivery_id}/reject",
    response_model=DeliveryProposal,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER))],
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def reject_delivery(
    delivery_id: str,
    payload: DeliveryDecisionRequest = DeliveryDecisionRequest(),
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Reject a pending delivery proposal with audit rationale."""
    return await store.reject_delivery(delivery_id, actor=payload.actor, reason=payload.reason)


@router.post(
    "/deliveries/{delivery_id}/status",
    response_model=DeliveryProposal,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER, UserRole.RESPONDER))],
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def update_delivery_status(
    delivery_id: str,
    payload: DeliveryStatusUpdateRequest,
    store: SimulationStateStore = Depends(get_store),
) -> DeliveryProposal:
    """Advance delivery status along the validated state machine."""
    return await store.update_delivery_status(
        delivery_id, payload.status, actor=payload.actor, note=payload.note
    )


@router.post(
    "/translate",
    response_model=TranslateResponse,
    dependencies=[
        Depends(
            require_roles(
                UserRole.ADMIN,
                UserRole.CONTROLLER,
                UserRole.WAREHOUSE_OPERATOR,
                UserRole.RESPONDER,
            )
        )
    ],
)
async def translate_relief_message(
    payload: TranslateRequest,
    translator: CloudTranslationService = Depends(get_translator),
) -> TranslateResponse:
    """Translate relief instructions into English, Telugu (te), or Hindi (hi) safely."""
    res = await translator.translate(
        text=payload.text,
        target_language=payload.target_language,
        source_language=payload.source_language,
    )
    return TranslateResponse(
        original_text=res.original_text,
        translated_text=res.translated_text,
        source_language=res.source_language,
        target_language=res.target_language,
        language_name=res.target_language_name,
        preserved_numbers=res.preserved_numbers,
        numbers_preserved_intact=res.numbers_preserved_intact,
        provider=res.provider,
        requires_human_review=res.requires_human_review,
        review_notice=res.review_notice,
    )


@router.post(
    "/briefing/draft-notice",
    response_model=DraftNoticeResponse,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.CONTROLLER))],
)
async def draft_relief_notice(
    payload: DraftNoticeRequest,
    vertex: VertexGeminiClient = Depends(get_vertex_client),
) -> DraftNoticeResponse:
    """Draft a relief dispatch notice anchored to deterministic quantities."""
    notice, source = await vertex.draft_relief_instruction(
        community_name=payload.community_name,
        supplies_summary=payload.supplies_summary,
        eta_minutes=payload.eta_minutes,
    )
    return DraftNoticeResponse(
        english_message=notice.english_message,
        safety_note=notice.safety_note,
        source=source,
    )


@router.get("/documents", response_model=DocumentsListResponse)
async def list_incident_documents(
    incident_id: Optional[str] = Query(default=None),
    storage: DocumentStorageService = Depends(get_storage),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentsListResponse:
    """List incident evidence/report documents."""
    return DocumentsListResponse(documents=storage.list_documents(incident_id=incident_id))


@router.post("/documents", response_model=IncidentDocumentRecord)
async def upload_incident_document(
    incident_id: str = Form(..., min_length=2, max_length=64),
    file: UploadFile = File(...),
    storage: DocumentStorageService = Depends(get_storage),
    user: AuthenticatedUser = Depends(
        require_roles(UserRole.ADMIN, UserRole.CONTROLLER, UserRole.RESPONDER)
    ),
) -> IncidentDocumentRecord:
    """Upload a validated incident report or evidence artifact (Cloud Storage or private vault)."""
    data = await file.read()
    return storage.upload_document(
        incident_id=incident_id,
        filename=file.filename or "evidence.txt",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        uploaded_by=user.uid,
    )


@router.get("/documents/{document_id}/download")
async def download_incident_document(
    document_id: str,
    storage: DocumentStorageService = Depends(get_storage),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    """Download private incident document bytes via authenticated backend proxy."""
    record, data = storage.get_document_bytes(document_id)
    return Response(
        content=data,
        media_type=record.content_type,
        headers={"Content-Disposition": f'attachment; filename="{record.filename}"'},
    )


@router.post("/events/pubsub", response_model=PubSubProcessResult)
async def receive_pubsub_push(
    envelope: PubSubPushEnvelope,
    token: Optional[str] = Query(default=None),
    pubsub: CloudPubSubService = Depends(get_pubsub),
) -> PubSubProcessResult:
    """Verify, deduplicate, and ingest Cloud Pub/Sub push delivery messages."""
    return pubsub.handle_push(envelope=envelope, verification_token=token)


@router.get("/mcp/tools", response_model=List[MCPToolDefinition])
async def list_mcp_tools(
    mcp: RippleRescueMCPServer = Depends(get_mcp),
    user: AuthenticatedUser = Depends(get_current_user),
) -> List[MCPToolDefinition]:
    """List scoped MCP tools accessible to the caller's RBAC role."""
    return mcp.list_tools(role=user.role)


@router.post("/mcp/invoke", response_model=MCPToolInvocationResponse)
async def invoke_mcp_tool(
    payload: MCPToolInvocationRequest,
    store: SimulationStateStore = Depends(get_store),
    translator: CloudTranslationService = Depends(get_translator),
    mcp: RippleRescueMCPServer = Depends(get_mcp),
    user: AuthenticatedUser = Depends(get_current_user),
) -> MCPToolInvocationResponse:
    """Execute a scoped MCP tool under strict caller RBAC authorization."""
    return await mcp.invoke(
        tool_name=payload.tool_name,
        arguments=payload.arguments,
        caller_role=user.role,
        store=store,
        translator=translator,
    )


@router.websocket("/ws")
async def realtime_events_ws(websocket: WebSocket) -> None:
    """WebSocket stream delivering real-time sequenced domain events with heartbeats."""
    await websocket.accept()
    store: SimulationStateStore = websocket.app.state.store
    queue = store.event_bus.subscribe()
    try:
        await websocket.send_json(
            {
                "event_id": "EVT-SYNC",
                "sequence": 0,
                "event_type": "connection.established",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": {"active_scenario_id": store.active_scenario_id},
            }
        )
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15.0)
                await websocket.send_json(event.model_dump())
            except asyncio.TimeoutError:
                await websocket.send_json(
                    {
                        "event_id": "EVT-HEARTBEAT",
                        "sequence": 0,
                        "event_type": "heartbeat",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "payload": {"status": "alive"},
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        store.event_bus.unsubscribe(queue)
