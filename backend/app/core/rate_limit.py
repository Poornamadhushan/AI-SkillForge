"""Sliding-window rate limiter and daily generation quota protection."""

from collections import defaultdict, deque
from datetime import datetime, timezone
import threading
import time
from typing import Deque, Dict, Optional

from app.core.config import Settings
from app.core.exceptions import RateLimitException
from app.db.base import StorageAdapter


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by user or client."""

    def __init__(self) -> None:
        self._events: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear recorded rate-limit timestamps (useful for test isolation)."""
        with self._lock:
            self._events.clear()

    def check(self, key: str, max_requests: int, window_seconds: int) -> int:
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
                    f"Too many requests right now. Please wait {retry_after}s and try again.",
                    retry_after_seconds=retry_after,
                    details={
                        "limit": max_requests,
                        "window_seconds": window_seconds,
                    },
                )

            bucket.append(now)
            return max(0, max_requests - len(bucket))


generation_rate_limiter = SlidingWindowRateLimiter()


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
