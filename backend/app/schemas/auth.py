"""Pydantic schemas for user authentication, OAuth 2.0, RBAC, session security, and API keys."""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.security import validate_password_complexity

UserRole = Literal["user", "admin"]
OAuthProvider = Literal["google", "github", "linkedin"]
ApiKeyScope = Literal["skills:read", "skills:write", "skills:generate"]


class UserRegisterRequest(BaseModel):
    """Payload to register a new user account."""

    email: str = Field(min_length=5, max_length=254)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Please enter a valid email address.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_password_complexity(value)


class UserLoginRequest(BaseModel):
    """Payload to authenticate an existing user."""

    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserProfileUpdateRequest(BaseModel):
    """Self-service profile update payload for authenticated users."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    avatar_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("avatar_url")
    @classmethod
    def validate_safe_avatar_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Avatar URL must begin with https:// or http://.")
        return cleaned


class PasswordChangeRequest(BaseModel):
    """Self-service password rotation (or initial password setup for OAuth accounts)."""

    current_password: Optional[str] = Field(default=None, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, value: str) -> str:
        return validate_password_complexity(value)


class UserPublic(BaseModel):
    """Safe user profile returned in API responses (never includes password hash)."""

    id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool = True
    daily_limit: Optional[int] = None
    avatar_url: Optional[str] = None
    auth_providers: List[str] = Field(default_factory=lambda: ["email"])
    created_at: str
    updated_at: str


class AuthTokenResponse(BaseModel):
    """JWT token and user profile returned on login/registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserPublic


class OAuthProviderStatus(BaseModel):
    """Public OAuth provider configuration readiness and callback metadata."""

    provider: OAuthProvider
    label: str
    enabled: bool
    callback_url: str


class AuthConfigResponse(BaseModel):
    """Public authentication configuration for login/signup screens."""

    signups_enabled: bool
    first_user_setup: bool
    oauth_providers: Dict[OAuthProvider, OAuthProviderStatus] = Field(
        default_factory=dict
    )


class OAuthAuthorizeResponse(BaseModel):
    """Signed provider authorization redirect URL returned when starting OAuth."""

    provider: OAuthProvider
    authorization_url: str


class OAuthTicketExchangeRequest(BaseModel):
    """Short-lived signed ticket exchanged for an API bearer JWT after OAuth callback."""

    ticket: str = Field(min_length=16, max_length=4096)


class PersonalApiKeyCreateRequest(BaseModel):
    """Request payload to issue a scoped Personal API Key for CLI or agent automation."""

    name: str = Field(min_length=2, max_length=80)
    scopes: List[ApiKeyScope] = Field(
        default_factory=lambda: ["skills:read"],
        min_length=1,
        max_length=3,
    )
    expires_in_days: Optional[int] = Field(default=90, ge=1, le=365)


class PersonalApiKeyPublic(BaseModel):
    """Stored metadata for a Personal API Key (never exposes plaintext secret)."""

    id: str
    name: str
    key_prefix: str
    scopes: List[str]
    expires_at: Optional[str] = None
    last_used_at: Optional[str] = None
    is_active: bool = True
    created_at: str


class PersonalApiKeyCreatedResponse(PersonalApiKeyPublic):
    """Response returned once upon API key creation containing the raw key."""

    api_key: str


class AdminUserRoleUpdate(BaseModel):
    """Admin request to update a user's role, active status, or custom daily limit."""

    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    daily_limit: Optional[int] = Field(default=None, ge=0, le=10000)
    use_default_daily_limit: bool = False
