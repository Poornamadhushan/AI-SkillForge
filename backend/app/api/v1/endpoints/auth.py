"""Authentication endpoints for registration, login, OAuth 2.0, public config, and active profile."""

from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import RedirectResponse

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.schemas.auth import (
    AuthConfigResponse,
    AuthTokenResponse,
    OAuthAuthorizeResponse,
    OAuthProvider,
    OAuthTicketExchangeRequest,
    UserLoginRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.schemas.common import APIResponse
from app.services.auth_service import AuthService
from app.services.dependencies import get_auth_service, get_current_user
from app.services.oauth_service import PROVIDER_LABELS

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get(
    "/config",
    response_model=APIResponse[AuthConfigResponse],
    summary="Get public signup and social OAuth configuration",
)
async def get_auth_config(
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthConfigResponse]:
    """Return open-signup flag, initial admin setup flag, and OAuth provider availability."""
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
    "/oauth/{provider}/authorize",
    response_model=APIResponse[OAuthAuthorizeResponse],
    summary="Start OAuth 2.0 / OIDC login with Google, GitHub, or LinkedIn",
)
async def start_oauth_login(
    provider: OAuthProvider,
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[OAuthAuthorizeResponse]:
    """Build a signed CSRF-protected provider authorization redirect URL."""
    result = auth_service.start_oauth(provider)
    return APIResponse(data=result)


@router.get(
    "/oauth/{provider}/callback",
    summary="Handle OAuth 2.0 callback redirect from Google, GitHub, or LinkedIn",
)
async def handle_oauth_callback(
    provider: OAuthProvider,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    error_description: Optional[str] = Query(default=None),
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    """Complete OAuth handshake and redirect back to the frontend Auth page."""
    frontend_auth_url = f"{settings.frontend_base_url.rstrip('/')}/auth"
    label = PROVIDER_LABELS.get(provider, provider.title())

    if error:
        friendly = (
            f"{label} sign-in was cancelled."
            if error == "access_denied"
            else (error_description or f"{label} sign-in returned error: {error}")
        )
        qs = urlencode({"oauth_error": friendly, "provider": provider})
        return RedirectResponse(url=f"{frontend_auth_url}?{qs}", status_code=302)

    if not code or not state:
        qs = urlencode(
            {
                "oauth_error": f"Missing authorization code or state from {label}.",
                "provider": provider,
            }
        )
        return RedirectResponse(url=f"{frontend_auth_url}?{qs}", status_code=302)

    try:
        ticket = await auth_service.complete_oauth_callback(
            provider=provider,
            code=code,
            state=state,
        )
        qs = urlencode({"oauth_ticket": ticket, "provider": provider})
        return RedirectResponse(url=f"{frontend_auth_url}?{qs}", status_code=302)
    except AppException as exc:
        qs = urlencode({"oauth_error": exc.message, "provider": provider})
        return RedirectResponse(url=f"{frontend_auth_url}?{qs}", status_code=302)
    except Exception:
        qs = urlencode(
            {
                "oauth_error": f"Unexpected error while signing in with {label}. Please try again.",
                "provider": provider,
            }
        )
        return RedirectResponse(url=f"{frontend_auth_url}?{qs}", status_code=302)


@router.post(
    "/oauth/exchange",
    response_model=APIResponse[AuthTokenResponse],
    summary="Exchange a short-lived OAuth callback ticket for a JWT access token",
)
async def exchange_oauth_ticket(
    payload: OAuthTicketExchangeRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Verify the short-lived callback ticket and return the user session token."""
    result = await auth_service.exchange_oauth_ticket(payload.ticket)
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
