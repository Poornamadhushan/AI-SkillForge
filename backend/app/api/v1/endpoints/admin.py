"""Administrator-only endpoints for overview, analytics, users, moderation, templates, settings, readiness, and audits."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.rate_limit import extract_client_ip
from app.schemas.auth import AdminUserRoleUpdate, UserPublic
from app.schemas.common import APIResponse
from app.schemas.platform import (
    AdminOverview,
    AdminSkillRow,
    AdminUserRow,
    AuditLogEntry,
    GenerationLogEntry,
    PlatformSettings,
    PlatformSettingsUpdate,
    ProductionReadinessReport,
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
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[UserPublic]:
    client_ip = extract_client_ip(request, settings)
    updated = await auth_service.update_user(
        target_user_id=user_id,
        payload=payload,
        acting_admin=admin_user,
        ip_address=client_ip,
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
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[dict]:
    client_ip = extract_client_ip(request, settings)
    await platform_service.delete_admin_skill(
        skill_id,
        acting_admin=admin_user,
        ip_address=client_ip,
    )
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
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[SkillTemplate]:
    client_ip = extract_client_ip(request, settings)
    created = await platform_service.create_template(
        payload,
        acting_admin=admin_user,
        ip_address=client_ip,
    )
    return APIResponse(data=created)


@router.put(
    "/templates/{template_id}",
    response_model=APIResponse[SkillTemplate],
    summary="Update a starter template (admin only)",
)
async def update_admin_template(
    template_id: str,
    payload: SkillTemplateUpdate,
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[SkillTemplate]:
    client_ip = extract_client_ip(request, settings)
    updated = await platform_service.update_template(
        template_id,
        payload,
        acting_admin=admin_user,
        ip_address=client_ip,
    )
    return APIResponse(data=updated)


@router.delete(
    "/templates/{template_id}",
    response_model=APIResponse[dict],
    summary="Delete a starter template (admin only)",
)
async def delete_admin_template(
    template_id: str,
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[dict]:
    client_ip = extract_client_ip(request, settings)
    await platform_service.delete_template(
        template_id,
        acting_admin=admin_user,
        ip_address=client_ip,
    )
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
    request: Request,
    admin_user: UserPublic = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[PlatformSettings]:
    client_ip = extract_client_ip(request, settings)
    cfg = await platform_service.update_platform_settings(
        payload,
        acting_admin=admin_user,
        ip_address=client_ip,
    )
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
    "/audit-logs",
    response_model=APIResponse[List[AuditLogEntry]],
    summary="List immutable security and administrative governance audit logs (admin only)",
)
async def list_audit_logs(
    limit: int = 100,
    offset: int = 0,
    action: Optional[str] = None,
    actor_user_id: Optional[str] = None,
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[AuditLogEntry]]:
    entries = await platform_service.list_audit_logs(
        limit=limit,
        offset=offset,
        action=action,
        actor_user_id=actor_user_id,
    )
    return APIResponse(data=entries)


@router.get(
    "/readiness",
    response_model=APIResponse[ProductionReadinessReport],
    summary="Evaluate live production readiness and security checklist (admin only)",
)
async def get_production_readiness(
    _admin: UserPublic = Depends(require_admin),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[ProductionReadinessReport]:
    report = await platform_service.get_production_readiness()
    return APIResponse(data=report)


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
            "auth_requests_per_window": settings.rate_limit_auth_requests,
            "auth_window_seconds": settings.rate_limit_auth_window_seconds,
            "generate_requests_per_window": settings.rate_limit_generate_requests,
            "generate_window_seconds": settings.rate_limit_generate_window_seconds,
            "daily_generation_cap_per_user": platform_cfg.default_daily_generation_limit,
            "evaluate_requests_per_window": settings.rate_limit_evaluate_requests,
            "evaluate_window_seconds": settings.rate_limit_evaluate_window_seconds,
            "daily_evaluation_cap_per_user": settings.rate_limit_daily_evaluation_cap_per_user,
            "max_prompt_chars": settings.ai_max_prompt_chars,
            "max_completion_tokens": platform_cfg.max_completion_tokens,
            "max_request_body_bytes": settings.max_request_body_bytes,
            "signups_enabled": platform_cfg.signups_enabled,
            "ai_review_enabled": platform_cfg.ai_review_enabled,
            "note": "App-level guardrails protect against accidental bursts; configure Azure Portal alerts for billing enforcement.",
        }
    )
