"""Shared response schemas for the AI SkillForge API."""

from datetime import datetime, timezone
from typing import Any, Dict, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

from app.ai.client import FoundryClientStatus
from app.ai.prompts.registry import PromptMetadata
from app.ai.token_tracker import TokenUsageSummary
from app.db.base import StorageHealth
from app.schemas.skill import SkillFile, SkillGenerationMetadata, SkillPackageMetadata

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard API envelope."""

    success: bool = True
    data: T
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HealthStatusPayload(BaseModel):
    """Health-check payload returned by /health and /api/v1/health."""

    status: str
    service: str
    version: str
    environment: str
    uptime_seconds: float
    storage: StorageHealth
    ai_integration: FoundryClientStatus


class SystemArchitectureStatus(BaseModel):
    """Comprehensive system foundation status for dashboard diagnostics."""

    app_name: str
    version: str
    environment: str
    api_prefix: str
    storage: StorageHealth
    ai_integration: FoundryClientStatus
    prompt_templates_count: int
    prompt_templates: List[PromptMetadata]
    token_usage: TokenUsageSummary
    capabilities: Dict[str, Any]


class SkillDraftCreate(BaseModel):
    """Schema for creating a manual skill draft or saving an unsaved generated package."""

    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60, default="engineering")
    description: str = Field(min_length=4, max_length=3500)
    objective: str = Field(default="", max_length=1200)
    status: str = Field(default="draft")
    owner_id: Optional[str] = Field(default=None, max_length=100)
    metadata: Optional[SkillPackageMetadata] = None
    files: List[SkillFile] = Field(default_factory=list)
    generation_metadata: Optional[SkillGenerationMetadata] = None


class SkillDraftRecord(SkillDraftCreate):
    """Persisted skill draft item."""

    id: str
    created_at: str
    updated_at: str
