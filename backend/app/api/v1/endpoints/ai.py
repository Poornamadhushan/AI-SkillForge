"""AI integration endpoints (status, prompt directory, token usage & logs)."""

from typing import List

from fastapi import APIRouter, Depends

from app.ai.client import FoundryClientStatus
from app.ai.prompts.registry import PromptMetadata
from app.ai.service import AIServiceInterface
from app.ai.token_tracker import TokenUsageLogEntry, TokenUsageSummary
from app.schemas.auth import UserPublic
from app.schemas.common import APIResponse
from app.services.dependencies import get_ai_service, get_current_user, require_admin

router = APIRouter(prefix="/ai", tags=["AI Foundation"])


@router.get(
    "/status",
    response_model=APIResponse[FoundryClientStatus],
    summary="Azure AI Foundry configuration status",
)
async def get_ai_status(
    _current_user: UserPublic = Depends(get_current_user),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[FoundryClientStatus]:
    """Return Azure AI Foundry readiness without making model calls or exposing keys."""
    return APIResponse(data=ai_service.get_integration_status())


@router.get(
    "/prompts",
    response_model=APIResponse[List[PromptMetadata]],
    summary="List registered prompt templates",
)
async def list_prompt_templates(
    _current_user: UserPublic = Depends(get_current_user),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[List[PromptMetadata]]:
    """List templates discovered in the prompt directory."""
    return APIResponse(data=ai_service.list_prompts())


@router.get(
    "/usage",
    response_model=APIResponse[TokenUsageSummary],
    summary="Get token usage tracking summary",
)
async def get_token_usage(
    current_user: UserPublic = Depends(get_current_user),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[TokenUsageSummary]:
    """Return aggregated token usage (global for admins, user-scoped for standard users)."""
    user_filter = None if current_user.role == "admin" else current_user.id
    summary = await ai_service.get_token_usage_summary(user_id=user_filter)
    return APIResponse(data=summary)


@router.get(
    "/usage/logs",
    response_model=APIResponse[List[TokenUsageLogEntry]],
    summary="List recent token usage log entries (admin only)",
)
async def list_token_usage_logs(
    limit: int = 50,
    offset: int = 0,
    _admin: UserPublic = Depends(require_admin),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> APIResponse[List[TokenUsageLogEntry]]:
    """Return paginated per-request token usage records for admin monitoring."""
    logs = await ai_service.list_token_usage_logs(limit=limit, offset=offset)
    return APIResponse(data=logs)
