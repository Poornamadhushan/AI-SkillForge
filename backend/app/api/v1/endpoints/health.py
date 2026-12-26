"""Health-check endpoints."""

import time

from fastapi import APIRouter, Depends

from app.ai.service import AIServiceInterface
from app.core.config import Settings, get_settings
from app.db.base import StorageAdapter
from app.db.factory import get_storage_adapter
from app.schemas.common import APIResponse, HealthStatusPayload
from app.services.dependencies import get_ai_service

router = APIRouter(tags=["Health"])

_START_TIME = time.monotonic()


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
    overall = "healthy" if storage_health.connected else "degraded"

    return APIResponse(
        data=HealthStatusPayload(
            status=overall,
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            uptime_seconds=round(time.monotonic() - _START_TIME, 2),
            storage=storage_health,
            ai_integration=ai_status,
        )
    )
