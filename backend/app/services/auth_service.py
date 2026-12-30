"""Authentication, OAuth 2.0, session security, Personal API Keys, and admin user service."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.core.logging import request_id_ctx
from app.core.security import (
    create_access_token,
    create_oauth_ticket_token,
    decode_access_token,
    decode_oauth_ticket_token,
    generate_personal_api_key,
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
    PasswordChangeRequest,
    PersonalApiKeyCreatedResponse,
    PersonalApiKeyCreateRequest,
    PersonalApiKeyPublic,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserPublic,
    UserRegisterRequest,
    UserRole,
)
from app.services.oauth_service import PROVIDER_LABELS, OAuthService, OAuthUserProfile
from app.services.platform_service import SETTINGS_COLLECTION, SETTINGS_ITEM_ID

MAX_ACTIVE_API_KEYS_PER_USER = 20


class AuthService:
    """Handles user lifecycle, credential verification, OAuth linking, sessions, API keys, and RBAC."""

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

    async def _audit(
        self,
        action: str,
        *,
        actor_user_id: Optional[str] = None,
        actor_email: Optional[str] = None,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        status: str = "success",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        await self._storage.record_audit_log(
            {
                "request_id": request_id_ctx.get("-"),
                "actor_user_id": actor_user_id,
                "actor_email": actor_email,
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "ip_address": ip_address,
                "status": status,
                "details": details or {},
            }
        )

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
            token_version=int(user_dict.get("token_version", 1)),
        )
        return AuthTokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_minutes=self._settings.auth_token_expire_minutes,
            user=public_user,
        )

    def _resolve_assigned_role(self, email: str, total_users: int) -> UserRole:
        """Assign initial user role honoring ADMIN_BOOTSTRAP_EMAILS when configured."""
        normalized_email = email.strip().lower()
        bootstrap_emails = self._settings.get_normalized_bootstrap_emails()
        if bootstrap_emails:
            return "admin" if normalized_email in bootstrap_emails else "user"
        if total_users == 0 and self._settings.allow_first_user_admin:
            return "admin"
        return "user"

    async def _are_signups_enabled(self) -> bool:
        stored = await self._storage.get_item(SETTINGS_COLLECTION, SETTINGS_ITEM_ID)
        if stored is None:
            return True
        return bool(stored.get("signups_enabled", True))

    async def get_auth_config(self) -> AuthConfigResponse:
        total_users = await self._storage.count_users()
        bootstrap_emails = self._settings.get_normalized_bootstrap_emails()
        first_user_setup = (
            total_users == 0
            and self._settings.allow_first_user_admin
            and not bootstrap_emails
        )
        signups_enabled = True if total_users == 0 else await self._are_signups_enabled()
        return AuthConfigResponse(
            signups_enabled=signups_enabled,
            first_user_setup=first_user_setup,
            oauth_providers=self._oauth.get_provider_statuses(),
        )

    async def register(
        self,
        payload: UserRegisterRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> AuthTokenResponse:
        """Register a new user with admin-bootstrap protection and audit logging."""
        total_users = await self._storage.count_users()
        bootstrap_emails = self._settings.get_normalized_bootstrap_emails()
        is_bootstrap_admin = payload.email in bootstrap_emails

        if total_users > 0 and not is_bootstrap_admin and not await self._are_signups_enabled():
            raise ForbiddenException(
                "New account registration is currently disabled by the administrator."
            )

        assigned_role = self._resolve_assigned_role(payload.email, total_users)

        user_record = {
            "id": f"usr_{uuid4().hex[:10]}",
            "email": payload.email,
            "full_name": payload.full_name.strip(),
            "role": assigned_role,
            "password_hash": hash_password(payload.password),
            "is_active": True,
            "daily_limit": None,
            "avatar_url": None,
            "token_version": 1,
        }
        stored = await self._storage.create_user(user_record)
        await self._audit(
            "auth.register",
            actor_user_id=stored["id"],
            actor_email=stored["email"],
            target_type="user",
            target_id=stored["id"],
            ip_address=ip_address,
            details={"role": assigned_role, "provider": "email"},
        )
        return self._build_token_response(stored)

    async def login(
        self,
        payload: UserLoginRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> AuthTokenResponse:
        """Authenticate user credentials, audit outcome, and return a signed JWT."""
        user = await self._storage.get_user_by_email(payload.email)
        if user is None:
            await self._audit(
                "auth.login.failed",
                actor_email=payload.email,
                ip_address=ip_address,
                status="failed",
                details={"reason": "unknown_email"},
            )
            raise AuthenticationException("Invalid email or password.")

        if is_oauth_only_password(user["password_hash"]):
            linked = [
                PROVIDER_LABELS.get(p, p.title())  # type: ignore[arg-type]
                for p in (user.get("auth_providers") or [])
                if p != "email"
            ]
            via = " / ".join(linked) if linked else "Google, GitHub, or LinkedIn"
            await self._audit(
                "auth.login.failed",
                actor_user_id=user["id"],
                actor_email=user["email"],
                ip_address=ip_address,
                status="failed",
                details={"reason": "oauth_only_account"},
            )
            raise AuthenticationException(
                f"This account uses {via} sign-in. Please continue with {via} above."
            )

        if not verify_password(payload.password, user["password_hash"]):
            await self._audit(
                "auth.login.failed",
                actor_user_id=user["id"],
                actor_email=user["email"],
                ip_address=ip_address,
                status="failed",
                details={"reason": "invalid_password"},
            )
            raise AuthenticationException("Invalid email or password.")

        if not user.get("is_active", True):
            await self._audit(
                "auth.login.failed",
                actor_user_id=user["id"],
                actor_email=user["email"],
                ip_address=ip_address,
                status="failed",
                details={"reason": "account_suspended"},
            )
            raise AuthenticationException(
                "This user account has been suspended by an administrator."
            )

        await self._audit(
            "auth.login.success",
            actor_user_id=user["id"],
            actor_email=user["email"],
            target_type="user",
            target_id=user["id"],
            ip_address=ip_address,
            details={"provider": "email"},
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

        # 3. Brand-new social user -> enforce signup policy & admin bootstrap rules
        total_users = await self._storage.count_users()
        bootstrap_emails = self._settings.get_normalized_bootstrap_emails()
        is_bootstrap_admin = profile.email.strip().lower() in bootstrap_emails
        if total_users > 0 and not is_bootstrap_admin and not await self._are_signups_enabled():
            raise ForbiddenException(
                "New account registration is currently disabled by the administrator."
            )

        assigned_role = self._resolve_assigned_role(profile.email, total_users)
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
                "token_version": 1,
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
        """Exchange provider code for profile, resolve user, and mint a 90s one-time ticket."""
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

    async def exchange_oauth_ticket(
        self,
        ticket: str,
        *,
        ip_address: Optional[str] = None,
    ) -> AuthTokenResponse:
        """Validate and atomically consume a 90-second OAuth ticket to prevent replay."""
        payload = decode_oauth_ticket_token(ticket, self._settings)
        jti = str(payload["jti"])
        user_id = str(payload["sub"])
        exp_ts = int(payload.get("exp") or 0)
        expires_iso = datetime.fromtimestamp(exp_ts, tz=timezone.utc).isoformat()

        first_use = await self._storage.consume_token_jti(
            jti=jti,
            purpose="oauth_ticket",
            expires_at=expires_iso,
            user_id=user_id,
        )
        if not first_use:
            await self._audit(
                "auth.oauth.replay_blocked",
                actor_user_id=user_id,
                ip_address=ip_address,
                status="failed",
                details={"provider": payload.get("provider")},
            )
            raise AuthenticationException(
                "Social login handshake ticket has already been used. Please sign in again."
            )

        user = await self._storage.get_user_by_id(user_id)
        if user is None:
            raise AuthenticationException("Authenticated user account was not found.")
        if not user.get("is_active", True):
            raise AuthenticationException(
                "This user account has been suspended by an administrator."
            )

        await self._audit(
            "auth.oauth.login",
            actor_user_id=user["id"],
            actor_email=user["email"],
            target_type="user",
            target_id=user["id"],
            ip_address=ip_address,
            details={"provider": payload.get("provider")},
        )
        return self._build_token_response(user)

    # --- Session Management & Account Self-Service ---
    async def logout_current_session(
        self,
        *,
        raw_token: str,
        current_user: UserPublic,
        ip_address: Optional[str] = None,
    ) -> None:
        """Revoke the caller's active Bearer JWT immediately."""
        payload = decode_access_token(raw_token, self._settings)
        jti = payload.get("jti")
        exp_ts = int(payload.get("exp") or 0)
        if jti and exp_ts > 0:
            expires_iso = datetime.fromtimestamp(exp_ts, tz=timezone.utc).isoformat()
            await self._storage.consume_token_jti(
                jti=str(jti),
                purpose="jwt_revoked",
                expires_at=expires_iso,
                user_id=current_user.id,
            )
        await self._audit(
            "auth.logout",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="session",
            ip_address=ip_address,
        )

    async def revoke_all_sessions(
        self,
        *,
        current_user: UserPublic,
        ip_address: Optional[str] = None,
    ) -> AuthTokenResponse:
        """Increment user's token_version to invalidate all previously issued JWTs across devices."""
        updated = await self._storage.update_user(
            current_user.id,
            {"bump_token_version": True},
        )
        if updated is None:
            raise NotFoundException("User account not found.")
        await self._audit(
            "auth.sessions.revoked",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="user",
            target_id=current_user.id,
            ip_address=ip_address,
            details={"new_token_version": updated.get("token_version")},
        )
        return self._build_token_response(updated)

    async def refresh_session(
        self,
        *,
        raw_token: str,
        current_user: UserPublic,
    ) -> AuthTokenResponse:
        """Rotate an active JWT by revoking the old JTI and issuing a fresh token."""
        payload = decode_access_token(raw_token, self._settings)
        jti = payload.get("jti")
        exp_ts = int(payload.get("exp") or 0)
        if jti and exp_ts > 0:
            expires_iso = datetime.fromtimestamp(exp_ts, tz=timezone.utc).isoformat()
            await self._storage.consume_token_jti(
                jti=str(jti),
                purpose="jwt_revoked",
                expires_at=expires_iso,
                user_id=current_user.id,
            )
        user = await self._storage.get_user_by_id(current_user.id)
        if user is None:
            raise AuthenticationException("Authenticated user no longer exists.")
        return self._build_token_response(user)

    async def update_profile(
        self,
        *,
        current_user: UserPublic,
        payload: UserProfileUpdateRequest,
        ip_address: Optional[str] = None,
    ) -> UserPublic:
        """Allow an authenticated user to update their display name or avatar URL."""
        updates: Dict[str, Any] = {}
        if payload.full_name is not None:
            updates["full_name"] = payload.full_name.strip()
        if "avatar_url" in payload.model_fields_set:
            updates["avatar_url"] = payload.avatar_url

        if not updates:
            return current_user

        updated = await self._storage.update_user(current_user.id, updates)
        if updated is None:
            raise NotFoundException("User account not found.")
        await self._audit(
            "auth.profile.updated",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="user",
            target_id=current_user.id,
            ip_address=ip_address,
            details={"fields": list(updates.keys())},
        )
        return self._to_public(updated)

    async def change_password(
        self,
        *,
        current_user: UserPublic,
        payload: PasswordChangeRequest,
        ip_address: Optional[str] = None,
    ) -> AuthTokenResponse:
        """Rotate password (or set initial password for OAuth users) and invalidate prior sessions."""
        user = await self._storage.get_user_by_id(current_user.id)
        if user is None:
            raise NotFoundException("User account not found.")

        oauth_only = is_oauth_only_password(user["password_hash"])
        if not oauth_only:
            if not payload.current_password:
                raise ValidationException("Current password is required to set a new password.")
            if not verify_password(payload.current_password, user["password_hash"]):
                await self._audit(
                    "auth.password.change_failed",
                    actor_user_id=current_user.id,
                    actor_email=current_user.email,
                    ip_address=ip_address,
                    status="failed",
                    details={"reason": "invalid_current_password"},
                )
                raise AuthenticationException("Current password is incorrect.")
            if payload.current_password == payload.new_password:
                raise ValidationException(
                    "New password must be different from your current password."
                )

        updated = await self._storage.update_user(
            current_user.id,
            {
                "password_hash": hash_password(payload.new_password),
                "bump_token_version": True,
            },
        )
        if updated is None:
            raise NotFoundException("User account not found.")

        await self._audit(
            "auth.password.changed",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="user",
            target_id=current_user.id,
            ip_address=ip_address,
            details={"was_oauth_only": oauth_only},
        )
        return self._build_token_response(updated)

    # --- Personal API Keys ---
    async def create_personal_api_key(
        self,
        *,
        current_user: UserPublic,
        payload: PersonalApiKeyCreateRequest,
        ip_address: Optional[str] = None,
    ) -> PersonalApiKeyCreatedResponse:
        """Create a SHA-256 hashed Personal API Key and return plaintext secret once."""
        existing = await self._storage.list_api_keys(current_user.id)
        active_count = sum(1 for k in existing if k.get("is_active", True))
        if active_count >= MAX_ACTIVE_API_KEYS_PER_USER:
            raise ValidationException(
                f"Maximum of {MAX_ACTIVE_API_KEYS_PER_USER} active Personal API Keys reached. Revoke unused keys first."
            )

        raw_key, key_prefix, key_hash = generate_personal_api_key()
        now = datetime.now(timezone.utc)
        expires_at = (
            (now + timedelta(days=payload.expires_in_days)).isoformat()
            if payload.expires_in_days
            else None
        )
        unique_scopes = list(dict.fromkeys(payload.scopes))
        key_id = f"key_{uuid4().hex[:10]}"

        saved = await self._storage.create_api_key(
            {
                "id": key_id,
                "user_id": current_user.id,
                "name": payload.name.strip(),
                "key_prefix": key_prefix,
                "key_hash": key_hash,
                "scopes": unique_scopes,
                "expires_at": expires_at,
                "created_at": now.isoformat(),
            }
        )
        await self._audit(
            "auth.api_key.created",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="api_key",
            target_id=key_id,
            ip_address=ip_address,
            details={"name": saved["name"], "scopes": unique_scopes, "prefix": key_prefix},
        )
        return PersonalApiKeyCreatedResponse(**saved, api_key=raw_key)

    async def list_personal_api_keys(
        self,
        *,
        current_user: UserPublic,
    ) -> List[PersonalApiKeyPublic]:
        rows = await self._storage.list_api_keys(current_user.id)
        return [PersonalApiKeyPublic(**r) for r in rows]

    async def revoke_personal_api_key(
        self,
        *,
        current_user: UserPublic,
        key_id: str,
        ip_address: Optional[str] = None,
    ) -> None:
        deleted = await self._storage.revoke_api_key(key_id, current_user.id)
        if not deleted:
            raise NotFoundException(f"Personal API key '{key_id}' not found.")
        await self._audit(
            "auth.api_key.revoked",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            target_type="api_key",
            target_id=key_id,
            ip_address=ip_address,
        )

    # --- Admin User Governance ---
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
        ip_address: Optional[str] = None,
    ) -> UserPublic:
        """Update a user's role, active status, or daily generation limit with session invalidation."""
        if target_user_id == acting_admin.id:
            if payload.role == "user":
                raise ValidationException("You cannot demote your own admin account.")
            if payload.is_active is False:
                raise ValidationException("You cannot suspend your own admin account.")

        updates: dict = {}
        if payload.role is not None:
            updates["role"] = payload.role
            updates["bump_token_version"] = True
        if payload.is_active is not None:
            updates["is_active"] = payload.is_active
            if payload.is_active is False:
                updates["bump_token_version"] = True
        if payload.use_default_daily_limit:
            updates["daily_limit"] = None
        elif payload.daily_limit is not None:
            updates["daily_limit"] = payload.daily_limit

        updated = await self._storage.update_user(target_user_id, updates)
        if updated is None:
            raise NotFoundException(f"User '{target_user_id}' not found.")

        audit_details = {k: v for k, v in updates.items() if k != "bump_token_version"}
        await self._audit(
            "admin.user.updated",
            actor_user_id=acting_admin.id,
            actor_email=acting_admin.email,
            target_type="user",
            target_id=target_user_id,
            ip_address=ip_address,
            details={"target_email": updated["email"], **audit_details},
        )
        return self._to_public(updated)
