"""FastAPI application entrypoint serving /api routes, WebSocket stream, and production SPA."""

import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import router as api_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger
from backend.app.gcp.cloud_logging import (
    configure_cloud_logging,
    log_structured,
    request_id_ctx,
)
from backend.app.gcp.firebase_auth import FirebaseAuthVerifier
from backend.app.gcp.storage_service import DocumentStorageService
from backend.app.gcp.translation_service import CloudTranslationService
from backend.app.gcp.vertex_gemini import VertexGeminiClient
from backend.app.mcp_server import RippleRescueMCPServer
from backend.app.services.state_store import SimulationStateStore

FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
logger = get_logger(__name__)


def create_app(
    settings: Settings | None = None, store: SimulationStateStore | None = None
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    logging_mode = configure_cloud_logging(resolved_settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        log_structured(logger, 20, "Ripple-Rescue API starting up", logging_mode=logging_mode)
        yield
        log_structured(logger, 20, "Ripple-Rescue API shutting down")

    app = FastAPI(
        title="Ripple-Rescue Emergency Logistics API",
        version="2.0.0",
        description=(
            "Real-time, multi-location emergency response and relief supply chain platform "
            "with 9 specialist agents, deterministic allocation, and Google Cloud integrations."
        ),
        lifespan=lifespan,
    )

    resolved_store = store or SimulationStateStore(resolved_settings)
    app.state.settings = resolved_settings
    app.state.store = resolved_store
    app.state.auth_verifier = FirebaseAuthVerifier(resolved_settings)
    app.state.vertex_gemini = VertexGeminiClient(resolved_settings)
    app.state.translation_service = CloudTranslationService(resolved_settings)
    app.state.document_storage = DocumentStorageService(resolved_settings)
    app.state.pubsub_service = resolved_store.pubsub_service
    app.state.mcp_server = RippleRescueMCPServer()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Dev-Role",
            "X-Dev-Actor",
            "X-Request-ID",
        ],
    )

    @app.middleware("http")
    async def security_and_observability_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = (
            request.headers.get("X-Request-ID", "").strip()[:64] or f"REQ-{uuid.uuid4().hex[:10]}"
        )
        token = request_id_ctx.set(req_id)
        t0 = time.perf_counter()
        try:
            content_len = request.headers.get("content-length")
            if content_len:
                try:
                    if int(content_len) > resolved_settings.max_request_body_bytes:
                        return JSONResponse(
                            status_code=413,
                            content={
                                "error": "payload_too_large",
                                "detail": (
                                    f"Request body exceeds limit of "
                                    f"{resolved_settings.max_request_body_bytes} bytes."
                                ),
                                "code": "HTTP_413",
                            },
                            headers={"X-Request-ID": req_id},
                        )
                except ValueError:
                    pass

            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if request.url.path.startswith("/api/"):
                log_structured(
                    logger,
                    20,
                    "API request completed",
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    duration_ms=duration_ms,
                )
            return response
        finally:
            request_id_ctx.reset(token)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "request_error",
                "detail": str(exc.detail),
                "code": f"HTTP_{exc.status_code}",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled server exception: %s", type(exc).__name__, exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "detail": "An unexpected internal error occurred.",
                "code": type(exc).__name__,
            },
        )

    app.include_router(api_router)

    if FRONTEND_DIST_DIR.is_dir():
        assets_dir = FRONTEND_DIST_DIR / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (FRONTEND_DIST_DIR / full_path).resolve()
            if (
                full_path
                and candidate.is_file()
                and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve()))
            ):
                return FileResponse(candidate)
            index_file = FRONTEND_DIST_DIR / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            raise HTTPException(status_code=404, detail="Frontend build not found.")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "127.0.0.1")
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=False)
