"""Authentication, registration, and admin user-management service."""

from typing import List
from uuid import uuid4

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.db.base import StorageAdapter
from app.schemas.auth import (
    AdminUserRoleUpdate,
    AuthConfigResponse,
    AuthTokenResponse,
    UserLoginRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.services.platform_service import SETTINGS_COLLECTION, SETTINGS_ITEM_ID


class AuthService:
    """Handles user lifecycle, credential verification, and RBAC."""

    def __init__(self, storage: StorageAdapter, settings: Settings) -> None:
        self._storage = storage
        self._settings = settings

    def _to_public(self, user_dict: dict) -> UserPublic:
        return UserPublic(
            id=user_dict["id"],
            email=user_dict["email"],
            full_name=user_dict["full_name"],
            role=user_dict["role"],
            is_active=bool(user_dict["is_active"]),
            daily_limit=user_dict.get("daily_limit"),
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
        }
        stored = await self._storage.create_user(user_record)
        return self._build_token_response(stored)

    async def login(self, payload: UserLoginRequest) -> AuthTokenResponse:
        """Authenticate user credentials and return a signed JWT."""
        user = await self._storage.get_user_by_email(payload.email)
        if user is None or not verify_password(payload.password, user["password_hash"]):
            raise AuthenticationException("Invalid email or password.")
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
