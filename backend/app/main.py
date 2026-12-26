"""Main FastAPI application entry point for AI SkillForge."""

from contextlib import asynccontextmanager
import time
from typing import AsyncIterator
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.health import health_check
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.db.factory import create_storage_adapter, set_storage_adapter

settings = get_settings()
configure_logging(log_level=settings.log_level, log_format=settings.log_format)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage storage initialization and graceful shutdown."""
    active_settings = get_settings()
    logger.info(
        "Starting %s v%s (env=%s, storage=%s)",
        active_settings.app_name,
        active_settings.app_version,
        active_settings.app_env,
        active_settings.storage_backend,
    )
    adapter = create_storage_adapter(active_settings)
    await adapter.connect()
    set_storage_adapter(adapter)
    try:
        yield
    finally:
        await adapter.disconnect()
        set_storage_adapter(None)
        logger.info("Shutdown complete for %s.", active_settings.app_name)


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    active_settings = get_settings()
    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="AI-Powered Skill Engineering Platform API",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{active_settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)

    # Versioned API routes (/api/v1/...)
    app.include_router(api_v1_router, prefix=active_settings.api_v1_prefix)

    # Convenience root & /health aliases
    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "service": active_settings.app_name,
            "version": active_settings.app_version,
            "api_v1": active_settings.api_v1_prefix,
            "docs": "/docs",
            "health": f"{active_settings.api_v1_prefix}/health",
        }

    app.add_api_route("/health", health_check, methods=["GET"], tags=["Health"])

    return app


app = create_application()
