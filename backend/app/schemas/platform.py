"""Schemas for platform settings, user quotas, starter templates, and admin analytics."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.skill import SkillRecord


class PlatformSettings(BaseModel):
    """Admin-editable platform configuration persisted in storage."""

    signups_enabled: bool = True
    default_daily_generation_limit: int = Field(default=10, ge=0, le=1000)
    max_completion_tokens: int = Field(default=3500, ge=256, le=16000)
    ai_review_enabled: bool = True
    announcement: str = Field(default="", max_length=300)


class PlatformSettingsUpdate(BaseModel):
    """Partial update for platform settings."""

    signups_enabled: Optional[bool] = None
    default_daily_generation_limit: Optional[int] = Field(default=None, ge=0, le=1000)
    max_completion_tokens: Optional[int] = Field(default=None, ge=256, le=16000)
    ai_review_enabled: Optional[bool] = None
    announcement: Optional[str] = Field(default=None, max_length=300)


class UserQuota(BaseModel):
    """User-facing daily generation allowance (no token or infrastructure details)."""

    daily_limit: int
    used_today: int
    remaining: int
    resets_at: str
    generation_available: bool
    unavailable_reason: Optional[str] = None
    ai_review_enabled: bool = True
    announcement: str = ""


InstructionsStyle = Literal["concise", "step_by_step", "strict_spec"]


class SkillTemplateBase(BaseModel):
    """Fields shared by starter template create/read models."""

    title: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    icon: str = Field(default="sparkles", max_length=40)
    summary: str = Field(min_length=4, max_length=300)
    description: str = Field(min_length=10, max_length=3500)
    objective: str = Field(default="", max_length=1200)
    target_environment: str = Field(default="Generic AI Agent", max_length=120)
    capabilities: List[str] = Field(default_factory=list, max_length=20)
    input_requirements: str = Field(default="", max_length=1500)
    expected_output_format: str = Field(default="", max_length=1500)
    constraints: str = Field(default="", max_length=1500)
    security_requirements: str = Field(default="", max_length=1500)
    instructions_style: InstructionsStyle = "step_by_step"
    is_active: bool = True
    sort_order: int = Field(default=100, ge=0, le=10000)


class SkillTemplateCreate(SkillTemplateBase):
    """Admin payload to create a starter template."""


class SkillTemplateUpdate(BaseModel):
    """Admin partial update for a starter template."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    icon: Optional[str] = Field(default=None, max_length=40)
    summary: Optional[str] = Field(default=None, min_length=4, max_length=300)
    description: Optional[str] = Field(default=None, min_length=10, max_length=3500)
    objective: Optional[str] = Field(default=None, max_length=1200)
    target_environment: Optional[str] = Field(default=None, max_length=120)
    capabilities: Optional[List[str]] = Field(default=None, max_length=20)
    input_requirements: Optional[str] = Field(default=None, max_length=1500)
    expected_output_format: Optional[str] = Field(default=None, max_length=1500)
    constraints: Optional[str] = Field(default=None, max_length=1500)
    security_requirements: Optional[str] = Field(default=None, max_length=1500)
    instructions_style: Optional[InstructionsStyle] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = Field(default=None, ge=0, le=10000)


class SkillTemplate(SkillTemplateBase):
    """Persisted starter template."""

    id: str
    created_at: str
    updated_at: str


class AdminOverview(BaseModel):
    """Headline platform metrics for the admin overview dashboard."""

    total_users: int
    active_users: int
    new_users_7d: int
    total_skills: int
    generations_today: int
    failures_today: int
    generations_7d: int
    tokens_today: int
    cost_today_usd: float
    tokens_30d: int
    cost_30d_usd: float
    ai_configured: bool
    signups_enabled: bool
    cost_is_estimate: bool = True


class DailyUsagePoint(BaseModel):
    """Aggregated usage for a single UTC day."""

    date: str
    generations: int = 0
    failures: int = 0
    evaluations: int = 0
    tokens: int = 0
    cost_usd: float = 0.0


class UserUsageRow(BaseModel):
    """Aggregated usage for a single user over the analytics window."""

    user_id: Optional[str] = None
    email: str = "(unknown)"
    full_name: str = ""
    generations: int = 0
    failures: int = 0
    tokens: int = 0
    cost_usd: float = 0.0


class UsageAnalytics(BaseModel):
    """Usage and estimated cost analytics for a time window."""

    days: int
    series: List[DailyUsagePoint]
    top_users: List[UserUsageRow]
    total_generations: int
    total_failures: int
    total_tokens: int
    total_cost_usd: float
    cost_is_estimate: bool = True


class GenerationLogEntry(BaseModel):
    """Single AI request log row with error details for troubleshooting."""

    id: int
    recorded_at: str
    request_id: str
    user_id: Optional[str] = None
    user_email: Optional[str] = None
    request_type: str
    status: str
    skill_name: Optional[str] = None
    deployment: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    latency_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class AdminUserRow(BaseModel):
    """User row for admin management with usage stats."""

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    daily_limit: Optional[int] = None
    effective_daily_limit: int
    skills_count: int = 0
    generations_today: int = 0
    total_generations: int = 0
    created_at: str
    updated_at: str


class AdminSkillRow(SkillRecord):
    """Skill record annotated with owner info for moderation."""

    owner_email: Optional[str] = None
    owner_name: Optional[str] = None


class AuditLogEntry(BaseModel):
    """Immutable security or administrative governance audit log entry."""

    id: int
    recorded_at: str
    request_id: str
    actor_user_id: Optional[str] = None
    actor_email: Optional[str] = None
    action: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    ip_address: Optional[str] = None
    status: str = "success"
    details: Dict[str, Any] = Field(default_factory=dict)


class ReadinessCheckItem(BaseModel):
    """Single production readiness check item."""

    id: str
    label: str
    status: Literal["pass", "warning", "fail"]
    detail: str


class ProductionReadinessReport(BaseModel):
    """Live production readiness and security posture report for administrators."""

    overall_status: Literal["ready", "warnings", "action_required"]
    readiness_score: int = Field(ge=0, le=100)
    environment: str
    pass_count: int
    warning_count: int
    fail_count: int
    storage_connected: bool
    checks: List[ReadinessCheckItem]
