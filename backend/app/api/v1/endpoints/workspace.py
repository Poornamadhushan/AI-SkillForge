"""End-user workspace endpoints for daily generation quota and starter templates."""

from typing import List

from fastapi import APIRouter, Depends

from app.schemas.auth import UserPublic
from app.schemas.common import APIResponse
from app.schemas.platform import SkillTemplate, UserQuota
from app.services.dependencies import get_current_user, get_platform_service
from app.services.platform_service import PlatformService

router = APIRouter(tags=["User Workspace"])


@router.get(
    "/workspace/quota",
    response_model=APIResponse[UserQuota],
    summary="Get user's remaining daily skill generations",
)
async def get_workspace_quota(
    current_user: UserPublic = Depends(get_current_user),
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[UserQuota]:
    """Return simple user-facing daily generation allowance ('7 of 10 left today')."""
    quota = await platform_service.get_user_quota(current_user)
    return APIResponse(data=quota)


@router.get(
    "/templates",
    response_model=APIResponse[List[SkillTemplate]],
    summary="List active starter skill templates",
)
async def list_public_templates(
    platform_service: PlatformService = Depends(get_platform_service),
) -> APIResponse[List[SkillTemplate]]:
    """Return active starter templates shown in the Create Skill gallery."""
    templates = await platform_service.list_templates(active_only=True)
    return APIResponse(data=templates)
