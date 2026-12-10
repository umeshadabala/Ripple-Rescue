"""FastAPI application entrypoint serving /api routes, WebSocket stream, and production SPA."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import router as api_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger
from backend.app.services.state_store import SimulationStateStore

FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
logger = get_logger(__name__)


def create_app(
    settings: Settings | None = None, store: SimulationStateStore | None = None
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        logger.info("Ripple-Rescue API starting up")
        yield
        logger.info("Ripple-Rescue API shutting down")

    app = FastAPI(
        title="Ripple-Rescue Emergency Logistics API",
        version="2.0.0",
        description=(
            "Real-time, multi-location emergency response and relief supply chain platform "
            "with 9 specialist agents, deterministic allocation, and persistent audit trails."
        ),
        lifespan=lifespan,
    )

    app.state.store = store or SimulationStateStore(resolved_settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next: object) -> Response:
        response: Response = await call_next(request)  # type: ignore[operator]
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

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
