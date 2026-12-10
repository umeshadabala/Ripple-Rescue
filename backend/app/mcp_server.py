"""Purpose-built, RBAC-scoped MCP-style tool registry for specialist agents."""

from typing import Any, Callable, Coroutine, Dict, List, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from backend.app.gcp.firebase_auth import UserRole
from backend.app.gcp.translation_service import CloudTranslationService
from backend.app.services.state_store import SimulationStateStore


class MCPToolDefinition(BaseModel):
    name: str
    description: str
    allowed_roles: List[UserRole]
    input_schema: Dict[str, Any]


class MCPToolInvocationRequest(BaseModel):
    tool_name: str = Field(..., min_length=2, max_length=64)
    arguments: Dict[str, Any] = Field(default_factory=dict)


class MCPToolInvocationResponse(BaseModel):
    tool_name: str
    caller_role: UserRole
    result: Dict[str, Any]


MCPHandler = Callable[
    [Dict[str, Any], SimulationStateStore, Optional[CloudTranslationService]],
    Coroutine[Any, Any, Dict[str, Any]],
]


class RippleRescueMCPServer:
    """Scoped, permission-controlled tool interface preventing unrestricted DB access."""

    def __init__(self) -> None:
        self._definitions: Dict[str, MCPToolDefinition] = {}
        self._handlers: Dict[str, MCPHandler] = {}
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        self._register(
            MCPToolDefinition(
                name="get_incident_summary",
                description="Return scoped summary for one incident_id without exposing raw secrets or system internals.",
                allowed_roles=[
                    UserRole.ADMIN,
                    UserRole.CONTROLLER,
                    UserRole.WAREHOUSE_OPERATOR,
                    UserRole.RESPONDER,
                ],
                input_schema={
                    "type": "object",
                    "properties": {"incident_id": {"type": "string"}},
                    "required": ["incident_id"],
                },
            ),
            self._handle_incident_summary,
        )
        self._register(
            MCPToolDefinition(
                name="check_warehouse_stock",
                description="Inspect read-only stock levels for a specified warehouse_id.",
                allowed_roles=[
                    UserRole.ADMIN,
                    UserRole.CONTROLLER,
                    UserRole.WAREHOUSE_OPERATOR,
                ],
                input_schema={
                    "type": "object",
                    "properties": {"warehouse_id": {"type": "string"}},
                    "required": ["warehouse_id"],
                },
            ),
            self._handle_warehouse_stock,
        )
        self._register(
            MCPToolDefinition(
                name="evaluate_route_corridor",
                description="Look up evaluated corridor distance, ETA, and active hazard flags between origin and destination.",
                allowed_roles=[
                    UserRole.ADMIN,
                    UserRole.CONTROLLER,
                    UserRole.RESPONDER,
                ],
                input_schema={
                    "type": "object",
                    "properties": {
                        "origin_id": {"type": "string"},
                        "destination_id": {"type": "string"},
                    },
                    "required": ["origin_id", "destination_id"],
                },
            ),
            self._handle_evaluate_corridor,
        )
        self._register(
            MCPToolDefinition(
                name="translate_relief_notice",
                description="Translate an operational notice into English, Telugu (te), or Hindi (hi) with review flag.",
                allowed_roles=[
                    UserRole.ADMIN,
                    UserRole.CONTROLLER,
                    UserRole.RESPONDER,
                ],
                input_schema={
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "target_language": {"type": "string", "enum": ["en", "te", "hi"]},
                    },
                    "required": ["text", "target_language"],
                },
            ),
            self._handle_translate_notice,
        )

    def _register(self, definition: MCPToolDefinition, handler: MCPHandler) -> None:
        self._definitions[definition.name] = definition
        self._handlers[definition.name] = handler

    def list_tools(self, role: Optional[UserRole] = None) -> List[MCPToolDefinition]:
        if role is None:
            return list(self._definitions.values())
        return [d for d in self._definitions.values() if role in d.allowed_roles]

    async def invoke(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        caller_role: UserRole,
        store: SimulationStateStore,
        translator: Optional[CloudTranslationService] = None,
    ) -> MCPToolInvocationResponse:
        defn = self._definitions.get(tool_name)
        if defn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Unknown MCP tool '{tool_name}'.",
            )
        if caller_role not in defn.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{caller_role.value}' is not permitted to invoke MCP tool '{tool_name}'.",
            )
        handler = self._handlers[tool_name]
        result = await handler(arguments, store, translator)
        return MCPToolInvocationResponse(
            tool_name=tool_name,
            caller_role=caller_role,
            result=result,
        )

    @staticmethod
    async def _handle_incident_summary(
        args: Dict[str, Any],
        store: SimulationStateStore,
        _translator: Optional[CloudTranslationService],
    ) -> Dict[str, Any]:
        inc_id = str(args.get("incident_id", "")).strip()
        if not inc_id:
            raise HTTPException(status_code=400, detail="incident_id is required.")
        await store.ensure_initialized()
        inc = next((i for i in store.emergency_incidents if i.id == inc_id), None)
        if inc is None:
            raise HTTPException(status_code=404, detail=f"Incident '{inc_id}' not found.")
        linked_comms = [c.id for c in store.communities if c.incident_id == inc_id]
        return {
            "id": inc.id,
            "title": inc.title,
            "location_name": inc.location_name,
            "severity_score": inc.severity_score,
            "affected_population": inc.affected_population,
            "status": inc.status.value,
            "community_ids": linked_comms,
        }

    @staticmethod
    async def _handle_warehouse_stock(
        args: Dict[str, Any],
        store: SimulationStateStore,
        _translator: Optional[CloudTranslationService],
    ) -> Dict[str, Any]:
        wh_id = str(args.get("warehouse_id", "")).strip()
        if not wh_id:
            raise HTTPException(status_code=400, detail="warehouse_id is required.")
        await store.ensure_initialized()
        wh = next((w for w in store.warehouses if w.id == wh_id), None)
        if wh is None:
            raise HTTPException(status_code=404, detail=f"Warehouse '{wh_id}' not found.")
        return {
            "id": wh.id,
            "name": wh.name,
            "available_stock": wh.available_stock.model_dump(),
            "reserved_stock": wh.reserved_stock.model_dump(),
            "dispatched_stock": wh.dispatched_stock.model_dump(),
        }

    @staticmethod
    async def _handle_evaluate_corridor(
        args: Dict[str, Any],
        store: SimulationStateStore,
        _translator: Optional[CloudTranslationService],
    ) -> Dict[str, Any]:
        origin_id = str(args.get("origin_id", "")).strip()
        dest_id = str(args.get("destination_id", "")).strip()
        if not origin_id or not dest_id:
            raise HTTPException(
                status_code=400, detail="origin_id and destination_id are required."
            )
        await store.ensure_initialized()
        route = next(
            (r for r in store.routes if r.origin_id == origin_id and r.destination_id == dest_id),
            None,
        )
        if route is None:
            raise HTTPException(
                status_code=404,
                detail=f"Corridor '{origin_id} -> {dest_id}' not found.",
            )
        return {
            "route_id": route.route_id,
            "distance_km": route.distance_km,
            "duration_minutes": route.duration_minutes,
            "intersects_hazard": route.intersects_hazard,
            "source": route.source,
            "safety_disclaimer": route.safety_disclaimer,
        }

    @staticmethod
    async def _handle_translate_notice(
        args: Dict[str, Any],
        _store: SimulationStateStore,
        translator: Optional[CloudTranslationService],
    ) -> Dict[str, Any]:
        text = str(args.get("text", "")).strip()
        target_lang = str(args.get("target_language", "te")).strip().lower()
        if not text:
            raise HTTPException(status_code=400, detail="text is required.")
        if translator is None:
            raise HTTPException(status_code=503, detail="Translation service unavailable.")
        res = await translator.translate(text, target_lang)
        return dict(res.model_dump())
