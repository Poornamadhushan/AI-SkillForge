"""Token usage tracking backed by StorageAdapter.

Records only actual usage metrics reported by the model API; never fabricates counts.
"""

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.logging import request_id_ctx
from app.db.base import StorageAdapter


class TokenUsageRecord(BaseModel):
    """Single AI operation token accounting entry."""

    request_id: str = Field(default_factory=lambda: request_id_ctx.get("-"))
    user_id: Optional[str] = None
    deployment: str
    prompt_name: str
    request_type: str = Field(default="skill_generation")
    status: str = Field(default="success")
    skill_name: Optional[str] = None
    prompt_tokens: Optional[int] = Field(ge=0, default=None)
    completion_tokens: Optional[int] = Field(ge=0, default=None)
    total_tokens: Optional[int] = Field(ge=0, default=None)
    estimated_cost_usd: Optional[float] = Field(ge=0.0, default=None)
    latency_ms: Optional[float] = Field(ge=0.0, default=None)
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    recorded_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TokenUsageLogEntry(TokenUsageRecord):
    """Persisted token usage log entry with row ID."""

    id: int


class TokenUsageSummary(BaseModel):
    """Aggregated token usage summary with transparent cost-estimate labeling."""

    tracking_enabled: bool
    total_requests: int = 0
    requests_with_usage: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    total_estimated_cost_usd: float = 0.0
    cost_is_estimate: bool = True


class TokenUsageTracker:
    """Records and summarizes token consumption through the active storage adapter."""

    def __init__(self, storage: StorageAdapter, enabled: bool = True) -> None:
        self._storage = storage
        self._enabled = enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def record(self, entry: TokenUsageRecord) -> None:
        """Persist a token usage entry when tracking is enabled."""
        if not self._enabled:
            return
        await self._storage.record_token_usage(entry.model_dump())

    async def get_summary(self, *, user_id: Optional[str] = None) -> TokenUsageSummary:
        """Return aggregated token usage statistics from storage."""
        summary = await self._storage.get_token_usage_summary(user_id=user_id)
        return TokenUsageSummary(
            tracking_enabled=self._enabled,
            total_requests=summary.get("total_requests", 0),
            requests_with_usage=summary.get("requests_with_usage", 0),
            total_prompt_tokens=summary.get("total_prompt_tokens", 0),
            total_completion_tokens=summary.get("total_completion_tokens", 0),
            total_tokens=summary.get("total_tokens", 0),
            total_estimated_cost_usd=summary.get("total_estimated_cost_usd", 0.0),
            cost_is_estimate=True,
        )

    async def list_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[TokenUsageLogEntry]:
        """Return recent token usage log entries."""
        rows = await self._storage.list_token_usage_logs(
            limit=limit,
            offset=offset,
            user_id=user_id,
        )
        return [TokenUsageLogEntry(**row) for row in rows]
