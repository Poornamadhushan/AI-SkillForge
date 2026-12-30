"""Health-check, liveness, and readiness probe endpoints."""

import time

from fastapi import APIRouter, Depends, Response, status

from app.ai.client import FoundryClientStatus
from app.ai.service import AIServiceInterface
from app.core.config import Settings, get_settings
from app.db.base import StorageAdapter, StorageHealth
from app.db.factory import get_storage_adapter
from app.schemas.common import APIResponse, HealthStatusPayload
from app.services.dependencies import get_ai_service

router = APIRouter(tags=["Health"])

_START_TIME = time.monotonic()


def _sanitize_for_public_health(
    storage_health: StorageHealth,
    ai_status: FoundryClientStatus,
    settings: Settings,
) -> tuple[StorageHealth, FoundryClientStatus]:
    """Strip internal filesystem paths and deployment identifiers in production public responses."""
    if settings.app_env != "production":
        return storage_health, ai_status

    safe_storage = StorageHealth(
        backend=storage_health.backend,
        status=storage_health.status,
        connected=storage_health.connected,
        details={},
    )
    safe_ai = FoundryClientStatus(
        provider=ai_status.provider,
        configured=ai_status.configured,
        live_execution_enabled=ai_status.live_execution_enabled,
        auth_mode=ai_status.auth_mode,
        project_name="(redacted)",
        api_version=ai_status.api_version,
        default_deployment="(redacted)" if ai_status.configured else "(unset)",
        missing_fields=[],
    )
    return safe_storage, safe_ai


@router.get(
    "/health",
    response_model=APIResponse[HealthStatusPayload],
    summary="Service health check",
)
async def health_check(
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[HealthStatusPayload]:
    """Check API, storage adapter, and AI integration foundation health."""
    storage_health = await storage.health_check()
    ai_status = ai_service.get_integration_status()
    safe_storage, safe_ai = _sanitize_for_public_health(
        storage_health, ai_status, settings
    )
    overall = "healthy" if storage_health.connected else "degraded"

    return APIResponse(
        data=HealthStatusPayload(
            status=overall,
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            uptime_seconds=round(time.monotonic() - _START_TIME, 2),
            storage=safe_storage,
            ai_integration=safe_ai,
        )
    )


@router.get(
    "/health/live",
    response_model=APIResponse[dict],
    summary="Container liveness probe",
)
async def liveness_probe(
    settings: Settings = Depends(get_settings),
) -> APIResponse[dict]:
    """Lightweight liveness check confirming the ASGI event loop is responsive."""
    return APIResponse(
        data={
            "status": "alive",
            "service": settings.app_name,
            "uptime_seconds": round(time.monotonic() - _START_TIME, 2),
        }
    )


@router.get(
    "/health/ready",
    response_model=APIResponse[dict],
    summary="Container readiness probe",
)
async def readiness_probe(
    response: Response,
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[dict]:
    """Readiness probe returning HTTP 503 if storage persistence is unavailable."""
    storage_health = await storage.health_check()
    ai_status = ai_service.get_integration_status()
    is_ready = storage_health.connected
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return APIResponse(
        success=is_ready,
        data={
            "status": "ready" if is_ready else "not_ready",
            "environment": settings.app_env,
            "storage_connected": storage_health.connected,
            "ai_configured": ai_status.configured,
        },
    )
