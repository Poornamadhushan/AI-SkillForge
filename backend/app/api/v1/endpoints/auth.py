"""Authentication endpoints for registration, login, OAuth 2.0, session management, and API keys."""

from typing import List, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import RedirectResponse

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.rate_limit import enforce_auth_rate_limit, extract_client_ip
from app.schemas.auth import (
    AuthConfigResponse,
    AuthTokenResponse,
    OAuthAuthorizeResponse,
    OAuthProvider,
    OAuthTicketExchangeRequest,
    PasswordChangeRequest,
    PersonalApiKeyCreatedResponse,
    PersonalApiKeyCreateRequest,
    PersonalApiKeyPublic,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.schemas.common import APIResponse
from app.services.auth_service import AuthService
from app.services.dependencies import (
    get_auth_service,
    get_current_user,
    require_interactive_jwt_user,
)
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
    request: Request,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Create a user account and return a JWT access token."""
    client_ip = extract_client_ip(request, settings)
    enforce_auth_rate_limit(
        client_ip=client_ip,
        action="register",
        settings=settings,
    )
    result = await auth_service.register(payload, ip_address=client_ip)
    return APIResponse(data=result)


@router.post(
    "/login",
    response_model=APIResponse[AuthTokenResponse],
    summary="Sign in with email and password",
)
async def login_user(
    payload: UserLoginRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Verify credentials with brute-force protection and return a JWT access token."""
    client_ip = extract_client_ip(request, settings)
    enforce_auth_rate_limit(
        client_ip=client_ip,
        action="login",
        settings=settings,
        identifier=payload.email,
    )
    result = await auth_service.login(payload, ip_address=client_ip)
    return APIResponse(data=result)


@router.get(
    "/oauth/{provider}/authorize",
    response_model=APIResponse[OAuthAuthorizeResponse],
    summary="Start OAuth 2.0 / OIDC login with Google, GitHub, or LinkedIn",
)
async def start_oauth_login(
    provider: OAuthProvider,
    request: Request,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[OAuthAuthorizeResponse]:
    """Build a signed CSRF-protected provider authorization redirect URL."""
    client_ip = extract_client_ip(request, settings)
    enforce_auth_rate_limit(
        client_ip=client_ip,
        action="oauth_start",
        settings=settings,
    )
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
    summary="Exchange a short-lived one-time OAuth callback ticket for a JWT access token",
)
async def exchange_oauth_ticket(
    payload: OAuthTicketExchangeRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Verify and consume the short-lived callback ticket and return the user session token."""
    client_ip = extract_client_ip(request, settings)
    enforce_auth_rate_limit(
        client_ip=client_ip,
        action="oauth_exchange",
        settings=settings,
    )
    result = await auth_service.exchange_oauth_ticket(
        payload.ticket,
        ip_address=client_ip,
    )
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


@router.patch(
    "/me",
    response_model=APIResponse[UserPublic],
    summary="Update the authenticated user's profile",
)
async def update_me(
    payload: UserProfileUpdateRequest,
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[UserPublic]:
    """Update full name or avatar URL on the current user's profile."""
    client_ip = extract_client_ip(request, settings)
    updated = await auth_service.update_profile(
        current_user=current_user,
        payload=payload,
        ip_address=client_ip,
    )
    return APIResponse(data=updated)


@router.post(
    "/change-password",
    response_model=APIResponse[AuthTokenResponse],
    summary="Rotate password and invalidate older sessions",
)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Change or set account password, invalidate prior JWTs, and return a fresh session token."""
    client_ip = extract_client_ip(request, settings)
    enforce_auth_rate_limit(
        client_ip=client_ip,
        action="change_password",
        settings=settings,
        identifier=current_user.email,
    )
    result = await auth_service.change_password(
        current_user=current_user,
        payload=payload,
        ip_address=client_ip,
    )
    return APIResponse(data=result)


@router.post(
    "/logout",
    response_model=APIResponse[dict],
    summary="Revoke the current Bearer JWT session token",
)
async def logout_session(
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[dict]:
    """Immediately revoke the active Bearer token JTI."""
    client_ip = extract_client_ip(request, settings)
    raw_jwt = getattr(request.state, "raw_jwt", "")
    await auth_service.logout_current_session(
        raw_token=raw_jwt,
        current_user=current_user,
        ip_address=client_ip,
    )
    return APIResponse(data={"logged_out": True})


@router.post(
    "/revoke-sessions",
    response_model=APIResponse[AuthTokenResponse],
    summary="Sign out all other active sessions across devices",
)
async def revoke_all_sessions(
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Increment session version to invalidate all older tokens and return a fresh JWT."""
    client_ip = extract_client_ip(request, settings)
    result = await auth_service.revoke_all_sessions(
        current_user=current_user,
        ip_address=client_ip,
    )
    return APIResponse(data=result)


@router.post(
    "/refresh",
    response_model=APIResponse[AuthTokenResponse],
    summary="Rotate the current Bearer JWT for a fresh session token",
)
async def refresh_session_token(
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[AuthTokenResponse]:
    """Revoke current token JTI and return a newly minted access token."""
    raw_jwt = getattr(request.state, "raw_jwt", "")
    result = await auth_service.refresh_session(
        raw_token=raw_jwt,
        current_user=current_user,
    )
    return APIResponse(data=result)


@router.get(
    "/api-keys",
    response_model=APIResponse[List[PersonalApiKeyPublic]],
    summary="List Personal API Keys for the authenticated user",
)
async def list_api_keys(
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[List[PersonalApiKeyPublic]]:
    """List scoped Personal API Keys owned by the current user."""
    keys = await auth_service.list_personal_api_keys(current_user=current_user)
    return APIResponse(data=keys)


@router.post(
    "/api-keys",
    response_model=APIResponse[PersonalApiKeyCreatedResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a scoped Personal API Key for CLI or agent workflows",
)
async def create_api_key(
    payload: PersonalApiKeyCreateRequest,
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[PersonalApiKeyCreatedResponse]:
    """Issue a new Personal API Key (plaintext secret returned only once)."""
    client_ip = extract_client_ip(request, settings)
    created = await auth_service.create_personal_api_key(
        current_user=current_user,
        payload=payload,
        ip_address=client_ip,
    )
    return APIResponse(data=created)


@router.delete(
    "/api-keys/{key_id}",
    response_model=APIResponse[dict],
    summary="Revoke a Personal API Key",
)
async def revoke_api_key(
    key_id: str,
    request: Request,
    current_user: UserPublic = Depends(require_interactive_jwt_user),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> APIResponse[dict]:
    """Permanently revoke a Personal API Key owned by the current user."""
    client_ip = extract_client_ip(request, settings)
    await auth_service.revoke_personal_api_key(
        current_user=current_user,
        key_id=key_id,
        ip_address=client_ip,
    )
    return APIResponse(data={"revoked": True, "id": key_id})
