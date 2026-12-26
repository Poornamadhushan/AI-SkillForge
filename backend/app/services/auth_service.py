"""Authentication, OAuth 2.0 social login, registration, and admin user-management service."""

from typing import List, Optional
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.core.security import (
    create_access_token,
    create_oauth_ticket_token,
    decode_oauth_ticket_token,
    hash_password,
    is_oauth_only_password,
    make_oauth_only_password_marker,
    verify_password,
)
from app.db.base import StorageAdapter
from app.schemas.auth import (
    AdminUserRoleUpdate,
    AuthConfigResponse,
    AuthTokenResponse,
    OAuthAuthorizeResponse,
    OAuthProvider,
    UserLoginRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.services.oauth_service import PROVIDER_LABELS, OAuthService, OAuthUserProfile
from app.services.platform_service import SETTINGS_COLLECTION, SETTINGS_ITEM_ID


class AuthService:
    """Handles user lifecycle, credential verification, OAuth linking, and RBAC."""

    def __init__(
        self,
        storage: StorageAdapter,
        settings: Settings,
        oauth_http_transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._storage = storage
        self._settings = settings
        self._oauth = OAuthService(settings, http_transport=oauth_http_transport)

    @property
    def oauth_service(self) -> OAuthService:
        return self._oauth

    def _to_public(self, user_dict: dict) -> UserPublic:
        return UserPublic(
            id=user_dict["id"],
            email=user_dict["email"],
            full_name=user_dict["full_name"],
            role=user_dict["role"],
            is_active=bool(user_dict["is_active"]),
            daily_limit=user_dict.get("daily_limit"),
            avatar_url=user_dict.get("avatar_url"),
            auth_providers=user_dict.get("auth_providers") or ["email"],
            created_at=user_dict["created_at"],
            updated_at=user_dict["updated_at"],
        )

    def _build_token_response(self, user_dict: dict) -> AuthTokenResponse:
        public_user = self._to_public(user_dict)
        token = create_access_token(
            user_id=public_user.id,
            email=public_user.email,
            role=public_user.role,
            settings=self._settings,
        )
        return AuthTokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_minutes=self._settings.auth_token_expire_minutes,
            user=public_user,
        )

    async def _are_signups_enabled(self) -> bool:
        stored = await self._storage.get_item(SETTINGS_COLLECTION, SETTINGS_ITEM_ID)
        if stored is None:
            return True
        return bool(stored.get("signups_enabled", True))

    async def get_auth_config(self) -> AuthConfigResponse:
        total_users = await self._storage.count_users()
        signups_enabled = True if total_users == 0 else await self._are_signups_enabled()
        return AuthConfigResponse(
            signups_enabled=signups_enabled,
            first_user_setup=total_users == 0,
            oauth_providers=self._oauth.get_provider_statuses(),
        )

    async def register(self, payload: UserRegisterRequest) -> AuthTokenResponse:
        """Register a new user. The first user in an empty workspace always becomes admin."""
        total_users = await self._storage.count_users()
        if total_users > 0 and not await self._are_signups_enabled():
            raise ForbiddenException(
                "New account registration is currently disabled by the administrator."
            )

        assigned_role = "admin" if total_users == 0 else "user"

        user_record = {
            "id": f"usr_{uuid4().hex[:10]}",
            "email": payload.email,
            "full_name": payload.full_name.strip(),
            "role": assigned_role,
            "password_hash": hash_password(payload.password),
            "is_active": True,
            "daily_limit": None,
            "avatar_url": None,
        }
        stored = await self._storage.create_user(user_record)
        return self._build_token_response(stored)

    async def login(self, payload: UserLoginRequest) -> AuthTokenResponse:
        """Authenticate user credentials and return a signed JWT."""
        user = await self._storage.get_user_by_email(payload.email)
        if user is None:
            raise AuthenticationException("Invalid email or password.")
        if is_oauth_only_password(user["password_hash"]):
            linked = [
                PROVIDER_LABELS.get(p, p.title())  # type: ignore[arg-type]
                for p in (user.get("auth_providers") or [])
                if p != "email"
            ]
            via = " / ".join(linked) if linked else "Google, GitHub, or LinkedIn"
            raise AuthenticationException(
                f"This account uses {via} sign-in. Please continue with {via} above."
            )
        if not verify_password(payload.password, user["password_hash"]):
            raise AuthenticationException("Invalid email or password.")
        if not user.get("is_active", True):
            raise AuthenticationException(
                "This user account has been suspended by an administrator."
            )
        return self._build_token_response(user)

    def start_oauth(self, provider: OAuthProvider) -> OAuthAuthorizeResponse:
        """Return the signed OAuth 2.0 authorization URL for the chosen social provider."""
        url = self._oauth.build_authorization_url(provider)
        return OAuthAuthorizeResponse(provider=provider, authorization_url=url)

    async def authenticate_oauth_profile(self, profile: OAuthUserProfile) -> dict:
        """Resolve, link, or create a user from a verified OAuth profile."""
        # 1. Check existing OAuth link
        user = await self._storage.get_user_by_oauth(
            profile.provider,
            profile.provider_user_id,
        )
        if user is not None:
            if not user.get("is_active", True):
                raise AuthenticationException(
                    "This user account has been suspended by an administrator."
                )
            updated = await self._storage.link_oauth_account(
                user_id=user["id"],
                provider=profile.provider,
                provider_user_id=profile.provider_user_id,
                provider_email=profile.email,
                avatar_url=profile.avatar_url,
            )
            return updated or user

        # 2. Check existing user with same verified email -> seamless account linking
        existing_by_email = await self._storage.get_user_by_email(profile.email)
        if existing_by_email is not None:
            if not existing_by_email.get("is_active", True):
                raise AuthenticationException(
                    "This user account has been suspended by an administrator."
                )
            linked = await self._storage.link_oauth_account(
                user_id=existing_by_email["id"],
                provider=profile.provider,
                provider_user_id=profile.provider_user_id,
                provider_email=profile.email,
                avatar_url=profile.avatar_url,
            )
            return linked or existing_by_email

        # 3. Brand-new social user -> enforce signup policy & first-user admin bootstrap
        total_users = await self._storage.count_users()
        if total_users > 0 and not await self._are_signups_enabled():
            raise ForbiddenException(
                "New account registration is currently disabled by the administrator."
            )

        assigned_role = "admin" if total_users == 0 else "user"
        clean_name = (profile.full_name or profile.email.split("@", 1)[0]).strip()
        if len(clean_name) < 2:
            clean_name = f"{clean_name} User".strip()

        new_user = await self._storage.create_user(
            {
                "id": f"usr_{uuid4().hex[:10]}",
                "email": profile.email,
                "full_name": clean_name[:120],
                "role": assigned_role,
                "password_hash": make_oauth_only_password_marker(),
                "is_active": True,
                "daily_limit": None,
                "avatar_url": profile.avatar_url,
            }
        )
        linked_new = await self._storage.link_oauth_account(
            user_id=new_user["id"],
            provider=profile.provider,
            provider_user_id=profile.provider_user_id,
            provider_email=profile.email,
            avatar_url=profile.avatar_url,
        )
        return linked_new or new_user

    async def complete_oauth_callback(
        self,
        *,
        provider: OAuthProvider,
        code: str,
        state: str,
    ) -> str:
        """Exchange provider code for profile, resolve user, and mint a 90s exchange ticket."""
        profile = await self._oauth.exchange_code_for_profile(
            provider=provider,
            code=code,
            state=state,
        )
        user = await self.authenticate_oauth_profile(profile)
        return create_oauth_ticket_token(
            user_id=user["id"],
            provider=provider,
            settings=self._settings,
        )

    async def exchange_oauth_ticket(self, ticket: str) -> AuthTokenResponse:
        """Validate a 90-second OAuth callback ticket and issue a full session JWT."""
        payload = decode_oauth_ticket_token(ticket, self._settings)
        user = await self._storage.get_user_by_id(str(payload["sub"]))
        if user is None:
            raise AuthenticationException("Authenticated user account was not found.")
        if not user.get("is_active", True):
            raise AuthenticationException(
                "This user account has been suspended by an administrator."
            )
        return self._build_token_response(user)

    async def list_users(self, limit: int = 100, offset: int = 0) -> List[UserPublic]:
        """Return all registered users (admin only)."""
        rows = await self._storage.list_users(limit=limit, offset=offset)
        return [self._to_public(row) for row in rows]

    async def update_user(
        self,
        *,
        target_user_id: str,
        payload: AdminUserRoleUpdate,
        acting_admin: UserPublic,
    ) -> UserPublic:
        """Update a user's role, active status, or daily generation limit."""
        if target_user_id == acting_admin.id:
            if payload.role == "user":
                raise ValidationException("You cannot demote your own admin account.")
            if payload.is_active is False:
                raise ValidationException("You cannot suspend your own admin account.")

        updates: dict = {}
        if payload.role is not None:
            updates["role"] = payload.role
        if payload.is_active is not None:
            updates["is_active"] = payload.is_active
        if payload.use_default_daily_limit:
            updates["daily_limit"] = None
        elif payload.daily_limit is not None:
            updates["daily_limit"] = payload.daily_limit

        updated = await self._storage.update_user(target_user_id, updates)
        if updated is None:
            raise NotFoundException(f"User '{target_user_id}' not found.")
        return self._to_public(updated)
