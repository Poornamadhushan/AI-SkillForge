"""System status and architecture diagnostics endpoints (admin only)."""

from fastapi import APIRouter, Depends

from app.ai.service import AIServiceInterface
from app.core.config import Settings, get_settings
from app.db.base import StorageAdapter
from app.db.factory import get_storage_adapter
from app.schemas.auth import UserPublic
from app.schemas.common import APIResponse, SystemArchitectureStatus
from app.services.dependencies import get_ai_service, require_admin

router = APIRouter(prefix="/system", tags=["System"])


@router.get(
    "/status",
    response_model=APIResponse[SystemArchitectureStatus],
    summary="Get platform architecture & diagnostics (admin only)",
)
async def get_system_status(
    _admin: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[SystemArchitectureStatus]:
    """Return diagnostics for storage, AI Foundry, prompts, and global token usage."""
    storage_health = await storage.health_check()
    ai_status = ai_service.get_integration_status()
    prompts = ai_service.list_prompts()
    token_usage = await ai_service.get_token_usage_summary()

    return APIResponse(
        data=SystemArchitectureStatus(
            app_name=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            api_prefix=settings.api_v1_prefix,
            storage=storage_health,
            ai_integration=ai_status,
            prompt_templates_count=len(prompts),
            prompt_templates=prompts,
            token_usage=token_usage,
            capabilities={
                "api_versioning": "v1",
                "storage_adapters": ["sqlite", "cosmos"],
                "ai_provider": "azure_ai_foundry",
                "live_ai_calls_enabled": ai_status.live_execution_enabled,
                "rbac_enabled": True,
                "rate_limiting_enabled": settings.rate_limit_enabled,
            },
        )
    )
