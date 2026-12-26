"""Administrator-only endpoints for overview, analytics, users, moderation, templates, settings, and logs."""

from typing import List, Optional

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.schemas.auth import AdminUserRoleUpdate, UserPublic
from app.schemas.common import APIResponse
from app.schemas.platform import (
    AdminOverview,
    AdminSkillRow,
    AdminUserRow,
    GenerationLogEntry,
    PlatformSettings,
    PlatformSettingsUpdate,
    SkillTemplate,
    SkillTemplateCreate,
    SkillTemplateUpdate,
    UsageAnalytics,
)
from app.services.auth_service import AuthService
from app.services.dependencies import (
    get_auth_service,
    get_platform_service,
    require_admin,
)
from app.services.platform_service import PlatformService

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/overview",
    response_model=APIResponse[AdminOverview],
    summary="Headline platform metrics (admin only)",
)
async def get_admin_overview(
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[AdminOverview]:
    overview = await platform_service.get_admin_overview()
    return APIResponse(data=overview)


@router.get(
    "/analytics",
    response_model=APIResponse[UsageAnalytics],
    summary="Daily and per-user token & cost analytics (admin only)",
)
async def get_usage_analytics(
    days: int = 14,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[UsageAnalytics]:
    analytics = await platform_service.get_usage_analytics(days=days)
    return APIResponse(data=analytics)


@router.get(
    "/users",
    response_model=APIResponse[List[AdminUserRow]],
    summary="List all registered users with usage and quota metrics (admin only)",
)
async def list_users(
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[AdminUserRow]]:
    users = await platform_service.list_admin_users()
    return APIResponse(data=users)


@router.patch(
    "/users/{user_id}",
    response_model=APIResponse[UserPublic],
    summary="Update a user's role, active status, or daily limit (admin only)",
)
async def update_user(
    user_id: str,
    payload: AdminUserRoleUpdate,
    admin_user: UserPublic = Depends(require_admin),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[UserPublic]:
    updated = await auth_service.update_user(
        target_user_id=user_id,
        payload=payload,
        acting_admin=admin_user,
    )
    return APIResponse(data=updated)


@router.get(
    "/skills",
    response_model=APIResponse[List[AdminSkillRow]],
    summary="List all users' skills for moderation (admin only)",
)
async def list_all_skills_for_moderation(
    search: str = "",
    category: str = "",
    limit: int = 200,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[AdminSkillRow]]:
    rows = await platform_service.list_admin_skills(
        search=search,
        category=category,
        limit=limit,
    )
    return APIResponse(data=rows)


@router.delete(
    "/skills/{skill_id}",
    response_model=APIResponse[dict],
    summary="Remove any user's skill (admin moderation)",
)
async def moderate_delete_skill(
    skill_id: str,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[dict]:
    await platform_service.delete_admin_skill(skill_id)
    return APIResponse(data={"deleted": True, "id": skill_id})


@router.get(
    "/templates",
    response_model=APIResponse[List[SkillTemplate]],
    summary="List all starter templates including inactive ones (admin only)",
)
async def list_admin_templates(
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[SkillTemplate]]:
    templates = await platform_service.list_templates(active_only=False)
    return APIResponse(data=templates)


@router.post(
    "/templates",
    response_model=APIResponse[SkillTemplate],
    status_code=status.HTTP_201_CREATED,
    summary="Create a starter template (admin only)",
)
async def create_admin_template(
    payload: SkillTemplateCreate,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[SkillTemplate]:
    created = await platform_service.create_template(payload)
    return APIResponse(data=created)


@router.put(
    "/templates/{template_id}",
    response_model=APIResponse[SkillTemplate],
    summary="Update a starter template (admin only)",
)
async def update_admin_template(
    template_id: str,
    payload: SkillTemplateUpdate,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[SkillTemplate]:
    updated = await platform_service.update_template(template_id, payload)
    return APIResponse(data=updated)


@router.delete(
    "/templates/{template_id}",
    response_model=APIResponse[dict],
    summary="Delete a starter template (admin only)",
)
async def delete_admin_template(
    template_id: str,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[dict]:
    await platform_service.delete_template(template_id)
    return APIResponse(data={"deleted": True, "id": template_id})


@router.get(
    "/settings",
    response_model=APIResponse[PlatformSettings],
    summary="Get editable platform settings (admin only)",
)
async def get_platform_settings(
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[PlatformSettings]:
    cfg = await platform_service.get_platform_settings()
    return APIResponse(data=cfg)


@router.put(
    "/settings",
    response_model=APIResponse[PlatformSettings],
    summary="Update editable platform settings (admin only)",
)
async def update_platform_settings(
    payload: PlatformSettingsUpdate,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[PlatformSettings]:
    cfg = await platform_service.update_platform_settings(payload)
    return APIResponse(data=cfg)


@router.get(
    "/logs",
    response_model=APIResponse[List[GenerationLogEntry]],
    summary="List generation logs with error details (admin only)",
)
async def list_generation_logs(
    limit: int = 100,
    offset: int = 0,
    status: Optional[str] = None,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[GenerationLogEntry]]:
    logs = await platform_service.list_generation_logs(
        limit=limit,
        offset=offset,
        status=status,
    )
    return APIResponse(data=logs)


@router.get(
    "/limits",
    response_model=APIResponse[dict],
    summary="Inspect configured rate-limit and budget guardrails (admin only)",
)
async def get_rate_limit_config(
    _admin: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[dict]:
    platform_cfg = await platform_service.get_platform_settings()
    return APIResponse(
        data={
            "rate_limit_enabled": settings.rate_limit_enabled,
            "generate_requests_per_window": settings.rate_limit_generate_requests,
            "generate_window_seconds": settings.rate_limit_generate_window_seconds,
            "daily_generation_cap_per_user": platform_cfg.default_daily_generation_limit,
            "max_prompt_chars": settings.ai_max_prompt_chars,
            "max_completion_tokens": platform_cfg.max_completion_tokens,
            "signups_enabled": platform_cfg.signups_enabled,
            "ai_review_enabled": platform_cfg.ai_review_enabled,
            "note": "App-level guardrails protect against accidental bursts; configure Azure Portal alerts for billing enforcement.",
        }
    )
