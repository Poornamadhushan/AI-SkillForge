"""Sliding-window rate limiters for auth brute-force defense, AI generation, and AI evaluation."""

from collections import defaultdict, deque
from datetime import datetime, timezone
import threading
import time
from typing import Deque, Dict, List, Optional

from fastapi import Request

from app.core.config import Settings
from app.core.exceptions import RateLimitException
from app.db.base import StorageAdapter


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by user or client IP."""

    _instances: List["SlidingWindowRateLimiter"] = []

    def __init__(self, *, reset_siblings: bool = False) -> None:
        self._events: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._reset_siblings = reset_siblings
        SlidingWindowRateLimiter._instances.append(self)

    def _clear_self(self) -> None:
        with self._lock:
            self._events.clear()

    def reset(self) -> None:
        """Clear recorded rate-limit timestamps (and sibling limiters when invoked in tests)."""
        if self._reset_siblings:
            for inst in SlidingWindowRateLimiter._instances:
                inst._clear_self()
        else:
            self._clear_self()

    def check(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
        *,
        message: Optional[str] = None,
    ) -> int:
        """Record an event if under quota; otherwise raise RateLimitException."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                raise RateLimitException(
                    message
                    or f"Too many requests right now. Please wait {retry_after}s and try again.",
                    retry_after_seconds=retry_after,
                    details={
                        "limit": max_requests,
                        "window_seconds": window_seconds,
                    },
                )

            bucket.append(now)
            return max(0, max_requests - len(bucket))


generation_rate_limiter = SlidingWindowRateLimiter(reset_siblings=True)
auth_rate_limiter = SlidingWindowRateLimiter()
evaluation_rate_limiter = SlidingWindowRateLimiter()


def extract_client_ip(request: Optional[Request], settings: Settings) -> str:
    """Safely extract caller IP address, trusting X-Forwarded-For only behind a configured proxy."""
    if request is None:
        return "unknown"
    if settings.trust_proxy_headers:
        forwarded = (request.headers.get("x-forwarded-for") or "").strip()
        if forwarded:
            return forwarded.split(",", 1)[0].strip()[:64] or "unknown"
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


def enforce_auth_rate_limit(
    *,
    client_ip: str,
    action: str,
    settings: Settings,
    identifier: str = "",
) -> None:
    """Protect authentication endpoints against credential stuffing and brute-force bursts."""
    if not settings.rate_limit_enabled:
        return

    auth_rate_limiter.check(
        key=f"auth:{action}:ip:{client_ip}",
        max_requests=settings.rate_limit_auth_requests,
        window_seconds=settings.rate_limit_auth_window_seconds,
        message="Too many authentication attempts. Please wait a moment before trying again.",
    )
    if identifier:
        auth_rate_limiter.check(
            key=f"auth:{action}:id:{identifier.strip().lower()}",
            max_requests=settings.rate_limit_auth_requests,
            window_seconds=settings.rate_limit_auth_window_seconds,
            message="Too many authentication attempts for this account. Please wait before retrying.",
        )


async def enforce_generation_limits(
    *,
    user_id: str,
    settings: Settings,
    storage: StorageAdapter,
    daily_cap_override: Optional[int] = None,
) -> None:
    """Enforce both short-window burst rate limit and persistent daily per-user cap."""
    if not settings.rate_limit_enabled:
        return

    generation_rate_limiter.check(
        key=f"gen:{user_id}",
        max_requests=settings.rate_limit_generate_requests,
        window_seconds=settings.rate_limit_generate_window_seconds,
    )

    effective_daily_cap = (
        daily_cap_override
        if daily_cap_override is not None
        else settings.rate_limit_daily_generation_cap_per_user
    )

    today_start = (
        datetime.now(timezone.utc)
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .isoformat()
    )
    used_today = await storage.count_user_requests_since(
        user_id=user_id,
        since_iso=today_start,
        request_type="skill_generation",
        only_successful=True,
    )
    if used_today >= effective_daily_cap:
        raise RateLimitException(
            f"You have reached your daily limit of {effective_daily_cap} skill generations. Your allowance resets at midnight UTC.",
            retry_after_seconds=3600,
            details={
                "daily_cap": effective_daily_cap,
                "used_today": used_today,
            },
        )


async def enforce_evaluation_limits(
    *,
    user_id: str,
    settings: Settings,
    storage: StorageAdapter,
    daily_cap_override: Optional[int] = None,
) -> None:
    """Enforce burst rate limit and daily cap on paid AI rubric evaluations."""
    if not settings.rate_limit_enabled:
        return

    evaluation_rate_limiter.check(
        key=f"eval:{user_id}",
        max_requests=settings.rate_limit_evaluate_requests,
        window_seconds=settings.rate_limit_evaluate_window_seconds,
    )

    effective_daily_cap = (
        daily_cap_override
        if daily_cap_override is not None
        else settings.rate_limit_daily_evaluation_cap_per_user
    )

    today_start = (
        datetime.now(timezone.utc)
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .isoformat()
    )
    used_today = await storage.count_user_requests_since(
        user_id=user_id,
        since_iso=today_start,
        request_type="skill_evaluation",
        only_successful=True,
    )
    if used_today >= effective_daily_cap:
        raise RateLimitException(
            f"You have reached your daily limit of {effective_daily_cap} AI quality reviews. Deterministic structural checks remain unlimited.",
            retry_after_seconds=3600,
            details={
                "daily_cap": effective_daily_cap,
                "used_today": used_today,
            },
        )
