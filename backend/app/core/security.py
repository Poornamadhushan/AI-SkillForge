"""Password hashing, JWT session tokens, OAuth state/tickets, and Personal API keys."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
from typing import Any, Dict, Tuple

import jwt

from app.core.config import Settings
from app.core.exceptions import AuthenticationException

PBKDF2_ITERATIONS = 260_000
OAUTH_ONLY_PASSWORD_PREFIX = "oauth_only$"
PERSONAL_API_KEY_PREFIX = "skf_"


def validate_password_complexity(password: str) -> str:
    """Validate password strength rules for account creation and password rotation."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one number.")
    return password


def make_oauth_only_password_marker() -> str:
    """Return an unmatchable password_hash sentinel for accounts created via OAuth."""
    return f"{OAUTH_ONLY_PASSWORD_PREFIX}{secrets.token_hex(16)}"


def is_oauth_only_password(stored_hash: str) -> bool:
    """Return True if the user account has no password set (OAuth-only login)."""
    return bool(stored_hash and stored_hash.startswith(OAUTH_ONLY_PASSWORD_PREFIX))


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        algorithm, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)


def generate_personal_api_key() -> Tuple[str, str, str]:
    """Generate a high-entropy personal API key and return (raw_key, key_prefix, sha256_hash)."""
    raw_key = f"{PERSONAL_API_KEY_PREFIX}{secrets.token_urlsafe(32)}"
    key_prefix = raw_key[:12]
    key_hash = hash_api_key(raw_key)
    return raw_key, key_prefix, key_hash


def hash_api_key(raw_key: str) -> str:
    """Return SHA-256 hex digest of a personal API key."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def is_personal_api_key(token: str) -> bool:
    """Return True if a credential string is a Personal API Key rather than a JWT."""
    return token.startswith(PERSONAL_API_KEY_PREFIX)


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: str,
    settings: Settings,
    token_version: int = 1,
) -> str:
    """Create a signed JWT access token with revocation JTI and session version."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.auth_token_expire_minutes)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "role": role,
        "ver": int(token_version),
        "jti": secrets.token_urlsafe(12),
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(
        payload,
        settings.get_effective_auth_secret(),
        algorithm=settings.auth_algorithm,
    )


def decode_access_token(token: str, settings: Settings) -> Dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.get_effective_auth_secret(),
            algorithms=[settings.auth_algorithm],
        )
        if not payload.get("sub") or payload.get("purpose") in (
            "oauth_state",
            "oauth_ticket",
        ):
            raise AuthenticationException("Invalid authentication token payload.")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationException("Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationException("Invalid authentication token.") from exc


def create_oauth_state_token(
    *,
    provider: str,
    settings: Settings,
    ttl_seconds: int = 600,
) -> str:
    """Create a signed, short-lived CSRF state token for OAuth 2.0 redirects."""
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "purpose": "oauth_state",
        "provider": provider,
        "nonce": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    return jwt.encode(
        payload,
        settings.get_effective_auth_secret(),
        algorithm=settings.auth_algorithm,
    )


def decode_oauth_state_token(
    *,
    state_token: str,
    expected_provider: str,
    settings: Settings,
) -> Dict[str, Any]:
    """Verify a signed OAuth 2.0 CSRF state token against the callback provider."""
    try:
        payload = jwt.decode(
            state_token,
            settings.get_effective_auth_secret(),
            algorithms=[settings.auth_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationException(
            "Sign-in session timed out. Please try signing in again."
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationException("Invalid OAuth state signature.") from exc

    if (
        payload.get("purpose") != "oauth_state"
        or payload.get("provider") != expected_provider
    ):
        raise AuthenticationException("OAuth state mismatch. Request rejected.")
    return payload


def create_oauth_ticket_token(
    *,
    user_id: str,
    provider: str,
    settings: Settings,
    ttl_seconds: int = 90,
) -> str:
    """Create a 90-second one-time exchange ticket so bearer JWTs never travel in URLs."""
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "purpose": "oauth_ticket",
        "sub": user_id,
        "provider": provider,
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    return jwt.encode(
        payload,
        settings.get_effective_auth_secret(),
        algorithm=settings.auth_algorithm,
    )


def decode_oauth_ticket_token(ticket: str, settings: Settings) -> Dict[str, Any]:
    """Decode and validate a short-lived OAuth exchange ticket."""
    try:
        payload = jwt.decode(
            ticket,
            settings.get_effective_auth_secret(),
            algorithms=[settings.auth_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationException(
            "Social login handshake expired. Please sign in again."
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationException("Invalid social login handshake ticket.") from exc

    if (
        payload.get("purpose") != "oauth_ticket"
        or not payload.get("sub")
        or not payload.get("jti")
    ):
        raise AuthenticationException("Malformed social login handshake ticket.")
    return payload
