"""Main FastAPI application entry point for AI SkillForge."""

from contextlib import asynccontextmanager
import time
from typing import AsyncIterator
from uuid import uuid4

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.endpoints.health import health_check, liveness_probe, readiness_probe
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
    """Manage startup validation, storage initialization, and graceful shutdown."""
    active_settings = get_settings()
    active_settings.validate_production_guardrails()
    logger.info(
        "Starting %s v%s (env=%s, storage=%s, docs=%s)",
        active_settings.app_name,
        active_settings.app_version,
        active_settings.app_env,
        active_settings.storage_backend,
        active_settings.should_enable_api_docs(),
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
    docs_enabled = active_settings.should_enable_api_docs()

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="AI-Powered Skill Engineering Platform API",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url=f"{active_settings.api_v1_prefix}/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )

    if active_settings.allowed_hosts and active_settings.allowed_hosts != ["*"]:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=active_settings.allowed_hosts,
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Request-ID",
            "X-API-Key",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-Process-Time-Ms",
            "Retry-After",
            "Content-Disposition",
        ],
    )

    @app.middleware("http")
    async def request_context_and_security_middleware(
        request: Request, call_next
    ) -> Response:
        raw_req_id = (request.headers.get("X-Request-ID") or "").strip()
        # Sanitize client-provided correlation ID to prevent log/header injection
        req_id = (
            raw_req_id[:64]
            if raw_req_id and all(c.isalnum() or c in "-_." for c in raw_req_id)
            else uuid4().hex[:12]
        )
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()

        try:
            # Enforce maximum HTTP request body size guard before parsing
            content_length = request.headers.get("content-length")
            max_bytes = active_settings.max_request_body_bytes
            if content_length is not None:
                try:
                    if int(content_length) > max_bytes:
                        return JSONResponse(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            content={
                                "success": False,
                                "error": {
                                    "code": "PAYLOAD_TOO_LARGE",
                                    "message": f"Request payload exceeds maximum allowed size ({max_bytes} bytes).",
                                    "details": {"max_bytes": max_bytes},
                                    "request_id": req_id,
                                },
                            },
                            headers={"X-Request-ID": req_id},
                        )
                except ValueError:
                    pass

            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Process-Time-Ms"] = str(elapsed_ms)

            # Standard production security headers
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault(
                "Referrer-Policy", "strict-origin-when-cross-origin"
            )
            response.headers.setdefault(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=(), payment=()",
            )
            response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")

            is_https = (
                request.url.scheme == "https"
                or (
                    active_settings.trust_proxy_headers
                    and request.headers.get("x-forwarded-proto", "").lower() == "https"
                )
            )
            if (
                active_settings.app_env == "production" or is_https
            ) and active_settings.hsts_max_age_seconds > 0:
                response.headers.setdefault(
                    "Strict-Transport-Security",
                    f"max-age={active_settings.hsts_max_age_seconds}; includeSubDomains",
                )

            path = request.url.path
            auth_prefix = f"{active_settings.api_v1_prefix}/auth"
            admin_prefix = f"{active_settings.api_v1_prefix}/admin"
            if path.startswith(auth_prefix) or path.startswith(admin_prefix):
                response.headers["Cache-Control"] = "no-store, max-age=0"
                response.headers["Pragma"] = "no-cache"

            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)

    # Versioned API routes (/api/v1/...)
    app.include_router(api_v1_router, prefix=active_settings.api_v1_prefix)

    # Convenience root & /health aliases
    @app.get("/", tags=["Root"])
    async def root() -> dict:
        payload = {
            "service": active_settings.app_name,
            "version": active_settings.app_version,
            "api_v1": active_settings.api_v1_prefix,
            "health": f"{active_settings.api_v1_prefix}/health",
        }
        if docs_enabled:
            payload["docs"] = "/docs"
        return payload

    app.add_api_route("/health", health_check, methods=["GET"], tags=["Health"])
    app.add_api_route("/health/live", liveness_probe, methods=["GET"], tags=["Health"])
    app.add_api_route("/health/ready", readiness_probe, methods=["GET"], tags=["Health"])

    return app


app = create_application()
