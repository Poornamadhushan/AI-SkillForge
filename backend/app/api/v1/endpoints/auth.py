"""Authentication endpoints for registration, login, public config, and active profile."""

from fastapi import APIRouter, Depends, status

from app.schemas.auth import (
    AuthConfigResponse,
    AuthTokenResponse,
    UserLoginRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.schemas.common import APIResponse
from app.services.auth_service import AuthService
from app.services.dependencies import get_auth_service, get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get(
    "/config",
    response_model=APIResponse[AuthConfigResponse],
    summary="Get public signup configuration",
)
async def get_auth_config(
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthConfigResponse]:
    """Return whether open signups are enabled and whether initial admin setup is pending."""
    cfg = await auth_service.get_auth_config()
    return APIResponse(data=cfg)


@router.post(
    "/register",
    response_model=APIResponse[AuthTokenResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register_user(
    payload: UserRegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Create a user account and return a JWT access token."""
    result = await auth_service.register(payload)
    return APIResponse(data=result)


@router.post(
    "/login",
    response_model=APIResponse[AuthTokenResponse],
    summary="Sign in with email and password",
)
async def login_user(
    payload: UserLoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Verify credentials and return a JWT access token."""
    result = await auth_service.login(payload)
    return APIResponse(data=result)


@router.get(
    "/me",
    response_model=APIResponse[UserPublic],
    summary="Get the currently authenticated user profile",
)
async def get_me(
    current_user: UserPublic = Depends(get_current_user),
) -> APIResponse[UserPublic]:
    """Return the authenticated user's profile and role."""
    return APIResponse(data=current_user)
