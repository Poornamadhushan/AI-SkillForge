"""Password hashing and JWT token utilities for authentication and RBAC."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
from typing import Any, Dict

import jwt

from app.core.config import Settings
from app.core.exceptions import AuthenticationException

PBKDF2_ITERATIONS = 260_000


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


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: str,
    settings: Settings,
) -> str:
    """Create a signed JWT access token for the authenticated user."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.auth_token_expire_minutes)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "role": role,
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
        if not payload.get("sub"):
            raise AuthenticationException("Invalid authentication token payload.")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationException("Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationException("Invalid authentication token.") from exc
