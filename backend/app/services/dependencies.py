"""Dependency factories for application services, JWT & API-Key authentication, and RBAC."""

from datetime import datetime, timezone
from typing import List

from fastapi import Depends, Request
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
from app.core.security import (
    decode_access_token,
    hash_api_key,
    is_personal_api_key,
)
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
    """Construct SkillService for generation, evaluation, CRUD, import, duplicate, and export."""
    return SkillService(
        storage=storage,
        ai_service=ai_service,
        settings=settings,
        platform_service=platform_service,
    )


def _enforce_api_key_scopes(request: Request, scopes: List[str], api_prefix: str) -> None:
    """Enforce least-privilege route and HTTP method boundaries for Personal API Keys."""
    path = request.url.path
    method = request.method.upper()

    for forbidden_segment in ("/auth", "/admin", "/system"):
        if path.startswith(f"{api_prefix}{forbidden_segment}"):
            raise ForbiddenException(
                "Personal API keys cannot access authentication or admin management endpoints."
            )

    if path.startswith(f"{api_prefix}/skills/generate"):
        if "skills:generate" not in scopes:
            raise ForbiddenException(
                "This Personal API key lacks the required 'skills:generate' scope."
            )
        return

    if path.endswith("/evaluate") and method == "POST":
        if not any(s in scopes for s in ("skills:read", "skills:write", "skills:generate")):
            raise ForbiddenException(
                "This Personal API key lacks permission to evaluate skills."
            )
        return

    if method in ("POST", "PUT", "PATCH", "DELETE"):
        if "skills:write" not in scopes:
            raise ForbiddenException(
                "This Personal API key lacks the required 'skills:write' scope."
            )
        return

    if not any(s in scopes for s in ("skills:read", "skills:write", "skills:generate")):
        raise ForbiddenException(
            "This Personal API key lacks the required 'skills:read' scope."
        )


def _to_user_public(user: dict) -> UserPublic:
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


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
    storage: StorageAdapter = Depends(get_storage_adapter),
) -> UserPublic:
    """Authenticate Bearer JWT or scoped Personal API Key and return active UserPublic."""
    header_api_key = (request.headers.get("X-API-Key") or "").strip()
    bearer_token = (
        credentials.credentials.strip()
        if credentials and credentials.credentials
        else ""
    )

    raw_credential = header_api_key or bearer_token
    if not raw_credential:
        raise AuthenticationException("Bearer authentication token is required.")

    # Path 1: Scoped Personal API Key (skf_...)
    if is_personal_api_key(raw_credential):
        key_record = await storage.get_api_key_by_hash(hash_api_key(raw_credential))
        if key_record is None or not key_record.get("is_active", True):
            raise AuthenticationException("Invalid or revoked Personal API key.")

        expires_at = key_record.get("expires_at")
        if expires_at and expires_at < datetime.now(timezone.utc).isoformat():
            raise AuthenticationException("Personal API key has expired.")

        _enforce_api_key_scopes(
            request,
            scopes=key_record.get("scopes") or [],
            api_prefix=settings.api_v1_prefix.rstrip("/"),
        )

        user = await storage.get_user_by_id(key_record["user_id"])
        if user is None:
            raise AuthenticationException("API key owner no longer exists.")
        if not user.get("is_active", True):
            raise AuthenticationException("User account is suspended.")

        await storage.touch_api_key_usage(key_record["id"])
        request.state.auth_method = "api_key"
        return _to_user_public(user)

    # Path 2: Interactive Session JWT
    payload = decode_access_token(raw_credential, settings)
    jti = payload.get("jti")
    if jti and await storage.is_token_jti_consumed(str(jti), purpose="jwt_revoked"):
        raise AuthenticationException("Authentication token has been signed out.")

    user_id = str(payload["sub"])
    user = await storage.get_user_by_id(user_id)
    if user is None:
        raise AuthenticationException("Authenticated user no longer exists.")
    if not user.get("is_active", True):
        raise AuthenticationException("User account is suspended.")

    token_ver = int(payload.get("ver", 1))
    current_ver = int(user.get("token_version", 1))
    if token_ver != current_ver:
        raise AuthenticationException(
            "Session has been invalidated. Please sign in again."
        )

    request.state.auth_method = "jwt"
    request.state.raw_jwt = raw_credential
    return _to_user_public(user)


async def require_interactive_jwt_user(
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Require an interactive JWT session (rejects Personal API keys)."""
    if getattr(request.state, "auth_method", "jwt") != "jwt":
        raise ForbiddenException(
            "This action requires an interactive user session rather than an API key."
        )
    return current_user


async def require_admin(
    current_user: UserPublic = Depends(require_interactive_jwt_user),
) -> UserPublic:
    """Enforce administrator role via interactive session on protected platform endpoints."""
    if current_user.role != "admin":
        raise ForbiddenException("Administrator privileges are required for this endpoint.")
    return current_user
