"""Dependency factories for application services, auth, and RBAC."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.ai.client import AzureFoundryClient
from app.ai.config import FoundryConfig
from app.ai.prompts.registry import PromptRegistry
from app.ai.service import AIServiceInterface, SkillForgeAIService
from app.ai.skill_evaluator import SkillEvaluatorEngine
from app.ai.skill_generator import SkillGeneratorEngine
from app.ai.token_tracker import TokenUsageTracker
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationException, ForbiddenException
from app.core.security import decode_access_token
from app.db.base import StorageAdapter
from app.db.factory import get_storage_adapter
from app.schemas.auth import UserPublic
from app.services.auth_service import AuthService
from app.services.platform_service import PlatformService
from app.services.skill_service import SkillService

_prompt_registry = PromptRegistry()
_bearer_scheme = HTTPBearer(auto_error=False)


def get_prompt_registry() -> PromptRegistry:
    """Return shared prompt registry instance."""
    return _prompt_registry


def get_ai_service(
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    prompt_registry: PromptRegistry = Depends(get_prompt_registry),
) -> AIServiceInterface:
    """Construct the AI service with Foundry client, prompts, tracker, generator, and evaluator."""
    foundry_config = FoundryConfig.from_settings(settings)
    client = AzureFoundryClient(foundry_config)
    tracker = TokenUsageTracker(
        storage=storage,
        enabled=foundry_config.token_tracking_enabled,
    )
    generator = SkillGeneratorEngine(
        client=client,
        config=foundry_config,
        prompt_registry=prompt_registry,
        token_tracker=tracker,
    )
    evaluator = SkillEvaluatorEngine(
        client=client,
        config=foundry_config,
        prompt_registry=prompt_registry,
        token_tracker=tracker,
    )
    return SkillForgeAIService(
        client=client,
        prompt_registry=prompt_registry,
        token_tracker=tracker,
        generator_engine=generator,
        evaluator_engine=evaluator,
    )


def get_platform_service(
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    ai_service: AIServiceInterface = Depends(get_ai_service),
) -> PlatformService:
    """Construct PlatformService."""
    return PlatformService(storage=storage, settings=settings, ai_service=ai_service)


def get_auth_service(
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
) -> AuthService:
    """Construct AuthService."""
    return AuthService(storage=storage, settings=settings)


def get_skill_service(
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
    ai_service: AIServiceInterface = Depends(get_ai_service),
    platform_service: PlatformService = Depends(get_platform_service),
) -> SkillService:
    """Construct SkillService for generation, evaluation, CRUD, and export."""
    return SkillService(
        storage=storage,
        ai_service=ai_service,
        settings=settings,
        platform_service=platform_service,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
) -> UserPublic:
    """Authenticate Bearer JWT and return the active UserPublic profile."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationException("Bearer authentication token is required.")

    payload = decode_access_token(credentials.credentials, settings)
    user_id = str(payload["sub"])
    user = await storage.get_user_by_id(user_id)
    if user is None:
        raise AuthenticationException("Authenticated user no longer exists.")
    if not user.get("is_active", True):
        raise AuthenticationException("User account is suspended.")

    return UserPublic(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
        is_active=bool(user["is_active"]),
        daily_limit=user.get("daily_limit"),
        avatar_url=user.get("avatar_url"),
        auth_providers=user.get("auth_providers") or ["email"],
        created_at=user["created_at"],
        updated_at=user["updated_at"],
    )


async def require_admin(
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Enforce administrator role on protected platform endpoints."""
    if current_user.role != "admin":
        raise ForbiddenException("Administrator privileges are required for this endpoint.")
    return current_user
