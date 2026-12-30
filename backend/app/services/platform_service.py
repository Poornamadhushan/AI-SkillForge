"""Platform service managing settings, quotas, templates, analytics, moderation, readiness, and audits."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.ai.service import AIServiceInterface
from app.core.config import Settings
from app.core.exceptions import NotFoundException
from app.core.logging import request_id_ctx
from app.db.base import StorageAdapter
from app.schemas.auth import UserPublic
from app.schemas.platform import (
    AdminOverview,
    AdminSkillRow,
    AdminUserRow,
    AuditLogEntry,
    DailyUsagePoint,
    GenerationLogEntry,
    PlatformSettings,
    PlatformSettingsUpdate,
    ProductionReadinessReport,
    ReadinessCheckItem,
    SkillTemplate,
    SkillTemplateCreate,
    SkillTemplateUpdate,
    UsageAnalytics,
    UserQuota,
    UserUsageRow,
)

SETTINGS_COLLECTION = "system"
SETTINGS_ITEM_ID = "platform_settings"


class PlatformService:
    """Business logic for platform settings, templates, quotas, readiness checks, and admin governance."""

    def __init__(
        self,
        storage: StorageAdapter,
        settings: Settings,
        ai_service: AIServiceInterface,
    ) -> None:
        self._storage = storage
        self._settings = settings
        self._ai_service = ai_service

    async def _audit(
        self,
        action: str,
        *,
        actor: Optional[UserPublic] = None,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        await self._storage.record_audit_log(
            {
                "request_id": request_id_ctx.get("-"),
                "actor_user_id": actor.id if actor else None,
                "actor_email": actor.email if actor else None,
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "ip_address": ip_address,
                "status": "success",
                "details": details or {},
            }
        )

    async def get_platform_settings(self) -> PlatformSettings:
        """Load persisted platform settings or fall back to environment defaults."""
        stored = await self._storage.get_item(SETTINGS_COLLECTION, SETTINGS_ITEM_ID)
        defaults = PlatformSettings(
            signups_enabled=True,
            default_daily_generation_limit=self._settings.rate_limit_daily_generation_cap_per_user,
            max_completion_tokens=self._settings.azure_ai_max_completion_tokens,
            ai_review_enabled=True,
            announcement="",
        )
        if not stored:
            return defaults
        merged = {
            **defaults.model_dump(),
            **{k: v for k, v in stored.items() if k in defaults.model_fields},
        }
        return PlatformSettings(**merged)

    async def update_platform_settings(
        self,
        payload: PlatformSettingsUpdate,
        *,
        acting_admin: Optional[UserPublic] = None,
        ip_address: Optional[str] = None,
    ) -> PlatformSettings:
        """Persist updated platform settings and record an audit trail event."""
        current = await self.get_platform_settings()
        updated_dict = current.model_dump()
        changed_fields: Dict[str, Any] = {}
        for field_name, value in payload.model_dump(exclude_unset=True).items():
            if value is not None:
                updated_dict[field_name] = value
                changed_fields[field_name] = value
        validated = PlatformSettings(**updated_dict)
        await self._storage.put_item(
            SETTINGS_COLLECTION,
            SETTINGS_ITEM_ID,
            validated.model_dump(),
        )
        await self._audit(
            "admin.settings.updated",
            actor=acting_admin,
            target_type="platform_settings",
            target_id=SETTINGS_ITEM_ID,
            ip_address=ip_address,
            details=changed_fields,
        )
        return validated

    def resolve_effective_daily_limit(
        self,
        user_daily_limit: Optional[int],
        platform_settings: PlatformSettings,
    ) -> int:
        """Return user's custom daily limit if set, otherwise the platform default."""
        if user_daily_limit is not None:
            return max(0, int(user_daily_limit))
        return platform_settings.default_daily_generation_limit

    async def get_user_quota(self, current_user: UserPublic) -> UserQuota:
        """Compute clean user-facing daily generation allowance without technical jargon."""
        platform_cfg = await self.get_platform_settings()
        daily_limit = self.resolve_effective_daily_limit(
            current_user.daily_limit, platform_cfg
        )

        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_start = today_start + timedelta(days=1)

        used_today = await self._storage.count_user_requests_since(
            user_id=current_user.id,
            since_iso=today_start.isoformat(),
            request_type="skill_generation",
            only_successful=True,
        )
        remaining = max(0, daily_limit - used_today)

        ai_status = self._ai_service.get_integration_status()
        available = ai_status.configured and remaining > 0
        reason: Optional[str] = None
        if not ai_status.configured:
            reason = "Skill generation is being configured by your administrator. You can still browse templates and edit existing skills."
        elif remaining <= 0:
            reason = f"You have used all {daily_limit} skill generations for today. Your allowance resets at midnight UTC."

        return UserQuota(
            daily_limit=daily_limit,
            used_today=used_today,
            remaining=remaining,
            resets_at=tomorrow_start.isoformat(),
            generation_available=available,
            unavailable_reason=reason,
            ai_review_enabled=platform_cfg.ai_review_enabled and ai_status.configured,
            announcement=platform_cfg.announcement,
        )

    # --- Starter Templates ---
    async def list_templates(self, *, active_only: bool = True) -> List[SkillTemplate]:
        rows = await self._storage.list_templates(active_only=active_only)
        return [SkillTemplate(**row) for row in rows]

    async def create_template(
        self,
        payload: SkillTemplateCreate,
        *,
        acting_admin: Optional[UserPublic] = None,
        ip_address: Optional[str] = None,
    ) -> SkillTemplate:
        tpl_id = f"tpl_{uuid4().hex[:10]}"
        saved = await self._storage.save_template({"id": tpl_id, **payload.model_dump()})
        await self._audit(
            "admin.template.created",
            actor=acting_admin,
            target_type="template",
            target_id=tpl_id,
            ip_address=ip_address,
            details={"title": saved["title"], "category": saved["category"]},
        )
        return SkillTemplate(**saved)

    async def update_template(
        self,
        template_id: str,
        payload: SkillTemplateUpdate,
        *,
        acting_admin: Optional[UserPublic] = None,
        ip_address: Optional[str] = None,
    ) -> SkillTemplate:
        existing = await self._storage.get_template(template_id)
        if existing is None:
            raise NotFoundException(f"Starter template '{template_id}' not found.")
        changes = payload.model_dump(exclude_unset=True)
        merged = {**existing, **changes}
        saved = await self._storage.save_template(merged)
        await self._audit(
            "admin.template.updated",
            actor=acting_admin,
            target_type="template",
            target_id=template_id,
            ip_address=ip_address,
            details={"title": saved["title"], "fields": list(changes.keys())},
        )
        return SkillTemplate(**saved)

    async def delete_template(
        self,
        template_id: str,
        *,
        acting_admin: Optional[UserPublic] = None,
        ip_address: Optional[str] = None,
    ) -> None:
        deleted = await self._storage.delete_template(template_id)
        if not deleted:
            raise NotFoundException(f"Starter template '{template_id}' not found.")
        await self._audit(
            "admin.template.deleted",
            actor=acting_admin,
            target_type="template",
            target_id=template_id,
            ip_address=ip_address,
        )

    # --- Admin Overview, Analytics, Moderation, Logs, Audit & Readiness ---
    async def get_admin_overview(self) -> AdminOverview:
        platform_cfg = await self.get_platform_settings()
        users = await self._storage.list_users(limit=10000, offset=0)
        total_skills = await self._storage.count_skills()

        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        seven_days_ago = (today_start - timedelta(days=6)).isoformat()
        thirty_days_ago = (today_start - timedelta(days=29)).isoformat()
        today_iso = today_start.isoformat()

        total_users = len(users)
        active_users = sum(1 for u in users if u.get("is_active", True))
        new_users_7d = sum(1 for u in users if u.get("created_at", "") >= seven_days_ago)

        rows_30d = await self._storage.list_token_usage_since(since_iso=thirty_days_ago)

        generations_today = 0
        failures_today = 0
        generations_7d = 0
        tokens_today = 0
        cost_today = 0.0
        tokens_30d = 0
        cost_30d = 0.0

        for r in rows_30d:
            rec_at = r.get("recorded_at", "")
            is_gen = r.get("request_type") == "skill_generation"
            is_failed = r.get("status") == "failed"
            toks = int(r.get("total_tokens") or 0)
            cost = float(r.get("estimated_cost_usd") or 0.0)

            tokens_30d += toks
            cost_30d += cost

            if rec_at >= seven_days_ago and is_gen and not is_failed:
                generations_7d += 1

            if rec_at >= today_iso:
                tokens_today += toks
                cost_today += cost
                if is_gen:
                    if is_failed:
                        failures_today += 1
                    else:
                        generations_today += 1
                elif is_failed:
                    failures_today += 1

        ai_status = self._ai_service.get_integration_status()
        return AdminOverview(
            total_users=total_users,
            active_users=active_users,
            new_users_7d=new_users_7d,
            total_skills=total_skills,
            generations_today=generations_today,
            failures_today=failures_today,
            generations_7d=generations_7d,
            tokens_today=tokens_today,
            cost_today_usd=round(cost_today, 6),
            tokens_30d=tokens_30d,
            cost_30d_usd=round(cost_30d, 6),
            ai_configured=ai_status.configured,
            signups_enabled=platform_cfg.signups_enabled,
            cost_is_estimate=True,
        )

    async def get_usage_analytics(self, days: int = 14) -> UsageAnalytics:
        clamped_days = max(1, min(90, days))
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_day = today_start - timedelta(days=clamped_days - 1)

        rows = await self._storage.list_token_usage_since(since_iso=start_day.isoformat())
        users = await self._storage.list_users(limit=10000, offset=0)
        users_by_id: Dict[str, dict] = {u["id"]: u for u in users}

        daily_map: Dict[str, DailyUsagePoint] = {}
        for offset in range(clamped_days):
            day_str = (start_day + timedelta(days=offset)).strftime("%Y-%m-%d")
            daily_map[day_str] = DailyUsagePoint(date=day_str)

        user_agg: Dict[str, UserUsageRow] = {}
        total_generations = 0
        total_failures = 0
        total_tokens = 0
        total_cost = 0.0

        for r in rows:
            day_key = (r.get("recorded_at") or "")[:10]
            req_type = r.get("request_type", "skill_generation")
            is_failed = r.get("status") == "failed"
            toks = int(r.get("total_tokens") or 0)
            cost = float(r.get("estimated_cost_usd") or 0.0)

            total_tokens += toks
            total_cost += cost

            point = daily_map.get(day_key)
            if point:
                point.tokens += toks
                point.cost_usd = round(point.cost_usd + cost, 6)
                if is_failed:
                    point.failures += 1
                    total_failures += 1
                elif req_type == "skill_evaluation":
                    point.evaluations += 1
                else:
                    point.generations += 1
                    total_generations += 1

            uid = r.get("user_id") or "anonymous"
            if uid not in user_agg:
                u_info = users_by_id.get(uid)
                user_agg[uid] = UserUsageRow(
                    user_id=uid if uid != "anonymous" else None,
                    email=u_info["email"] if u_info else "(system/unknown)",
                    full_name=u_info["full_name"] if u_info else "",
                )
            urow = user_agg[uid]
            urow.tokens += toks
            urow.cost_usd = round(urow.cost_usd + cost, 6)
            if is_failed:
                urow.failures += 1
            elif req_type == "skill_generation":
                urow.generations += 1

        top_users = sorted(
            user_agg.values(),
            key=lambda x: (x.tokens, x.generations),
            reverse=True,
        )[:25]

        return UsageAnalytics(
            days=clamped_days,
            series=list(daily_map.values()),
            top_users=top_users,
            total_generations=total_generations,
            total_failures=total_failures,
            total_tokens=total_tokens,
            total_cost_usd=round(total_cost, 6),
            cost_is_estimate=True,
        )

    async def list_admin_users(self) -> List[AdminUserRow]:
        platform_cfg = await self.get_platform_settings()
        users = await self._storage.list_users(limit=1000, offset=0)
        all_skills = await self._storage.list_skills(limit=5000, offset=0)
        skills_per_user: Dict[str, int] = defaultdict(int)
        for s in all_skills:
            if s.get("owner_id"):
                skills_per_user[s["owner_id"]] += 1

        today_iso = (
            datetime.now(timezone.utc)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .isoformat()
        )
        all_logs = await self._storage.list_token_usage_logs(limit=5000, offset=0)
        today_gens: Dict[str, int] = defaultdict(int)
        total_gens: Dict[str, int] = defaultdict(int)
        for log in all_logs:
            uid = log.get("user_id")
            if (
                uid
                and log.get("request_type") == "skill_generation"
                and log.get("status") != "failed"
            ):
                total_gens[uid] += 1
                if (log.get("recorded_at") or "") >= today_iso:
                    today_gens[uid] += 1

        result: List[AdminUserRow] = []
        for u in users:
            uid = u["id"]
            eff = self.resolve_effective_daily_limit(u.get("daily_limit"), platform_cfg)
            result.append(
                AdminUserRow(
                    id=uid,
                    email=u["email"],
                    full_name=u["full_name"],
                    role=u["role"],
                    is_active=bool(u["is_active"]),
                    daily_limit=u.get("daily_limit"),
                    effective_daily_limit=eff,
                    skills_count=skills_per_user[uid],
                    generations_today=today_gens[uid],
                    total_generations=total_gens[uid],
                    created_at=u["created_at"],
                    updated_at=u["updated_at"],
                )
            )
        return result

    async def list_admin_skills(
        self,
        *,
        search: str = "",
        category: str = "",
        limit: int = 200,
    ) -> List[AdminSkillRow]:
        skills = await self._storage.list_skills(limit=limit, offset=0)
        users = await self._storage.list_users(limit=2000, offset=0)
        users_by_id = {u["id"]: u for u in users}

        q = search.strip().lower()
        cat = category.strip().lower()

        rows: List[AdminSkillRow] = []
        for s in skills:
            owner = users_by_id.get(s.get("owner_id") or "")
            owner_email = owner["email"] if owner else None
            owner_name = owner["full_name"] if owner else None
            if cat and cat != "all" and s.get("category", "").lower() != cat:
                continue
            if q:
                haystack = " ".join(
                    [
                        s.get("name", ""),
                        s.get("description", ""),
                        s.get("category", ""),
                        owner_email or "",
                        owner_name or "",
                    ]
                ).lower()
                if q not in haystack:
                    continue

            rows.append(
                AdminSkillRow(
                    **s,
                    owner_email=owner_email,
                    owner_name=owner_name,
                )
            )
        return rows

    async def delete_admin_skill(
        self,
        skill_id: str,
        *,
        acting_admin: Optional[UserPublic] = None,
        ip_address: Optional[str] = None,
    ) -> None:
        existing = await self._storage.get_skill(skill_id)
        deleted = await self._storage.delete_skill(skill_id)
        if not deleted:
            raise NotFoundException(f"Skill '{skill_id}' not found.")
        await self._audit(
            "admin.skill.deleted",
            actor=acting_admin,
            target_type="skill",
            target_id=skill_id,
            ip_address=ip_address,
            details={
                "skill_name": existing.get("name") if existing else None,
                "owner_id": existing.get("owner_id") if existing else None,
            },
        )

    async def list_generation_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        status: Optional[str] = None,
    ) -> List[GenerationLogEntry]:
        logs = await self._storage.list_token_usage_logs(
            limit=limit,
            offset=offset,
            status=status if status in ("success", "failed") else None,
        )
        users = await self._storage.list_users(limit=2000, offset=0)
        emails_by_id = {u["id"]: u["email"] for u in users}

        entries: List[GenerationLogEntry] = []
        for row in logs:
            uid = row.get("user_id")
            entries.append(
                GenerationLogEntry(
                    id=int(row["id"]),
                    recorded_at=row["recorded_at"],
                    request_id=row.get("request_id", "-"),
                    user_id=uid,
                    user_email=emails_by_id.get(uid) if uid else None,
                    request_type=row.get("request_type", "skill_generation"),
                    status=row.get("status") or "success",
                    skill_name=row.get("skill_name"),
                    deployment=row.get("deployment", "unconfigured"),
                    prompt_tokens=row.get("prompt_tokens"),
                    completion_tokens=row.get("completion_tokens"),
                    total_tokens=row.get("total_tokens"),
                    estimated_cost_usd=row.get("estimated_cost_usd"),
                    latency_ms=row.get("latency_ms"),
                    error_code=row.get("error_code"),
                    error_message=row.get("error_message"),
                )
            )
        return entries

    async def list_audit_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        action: Optional[str] = None,
        actor_user_id: Optional[str] = None,
    ) -> List[AuditLogEntry]:
        rows = await self._storage.list_audit_logs(
            limit=max(1, min(500, limit)),
            offset=max(0, offset),
            action=action,
            actor_user_id=actor_user_id,
        )
        return [AuditLogEntry(**row) for row in rows]

    async def get_production_readiness(self) -> ProductionReadinessReport:
        """Evaluate live environment, security settings, and storage health for production."""
        report = self._settings.evaluate_production_readiness()
        storage_health = await self._storage.health_check()
        checks = [ReadinessCheckItem(**c) for c in report["checks"]]
        return ProductionReadinessReport(
            overall_status=report["overall_status"],
            readiness_score=report["readiness_score"],
            environment=report["environment"],
            pass_count=report["pass_count"],
            warning_count=report["warning_count"],
            fail_count=report["fail_count"],
            storage_connected=storage_health.connected,
            checks=checks,
        )
