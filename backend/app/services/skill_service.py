"""Domain service for generating, evaluating, persisting, updating, and exporting skill packages."""

from datetime import datetime, timezone
import io
from typing import List, Optional, Tuple
from uuid import uuid4
import zipfile

from app.ai.service import AIServiceInterface
from app.core.config import Settings
from app.core.exceptions import ForbiddenException, NotFoundException, ValidationException
from app.core.rate_limit import enforce_generation_limits
from app.db.base import StorageAdapter
from app.schemas.auth import UserPublic
from app.schemas.common import SkillDraftCreate
from app.schemas.skill import (
    SkillEvaluationReport,
    SkillEvaluationRequest,
    SkillGenerateRequest,
    SkillGenerationResponse,
    SkillRecord,
    SkillUpdateRequest,
    slugify_skill_name,
    validate_safe_package_path,
)
from app.services.platform_service import PlatformService


class SkillService:
    """Orchestrates skill package generation, evaluation, ownership-scoped CRUD, and ZIP export."""

    def __init__(
        self,
        storage: StorageAdapter,
        ai_service: AIServiceInterface,
        settings: Settings,
        platform_service: PlatformService,
    ) -> None:
        self._storage = storage
        self._ai_service = ai_service
        self._settings = settings
        self._platform_service = platform_service

    def _assert_access(self, skill: SkillRecord, current_user: UserPublic) -> None:
        if current_user.role == "admin":
            return
        if skill.owner_id != current_user.id:
            raise ForbiddenException("You do not have access to this skill package.")

    async def generate_skill(
        self,
        request: SkillGenerateRequest,
        *,
        current_user: UserPublic,
    ) -> SkillGenerationResponse:
        """Enforce rate/daily limits, generate a skill via Azure AI Foundry, and optionally save."""
        platform_cfg = await self._platform_service.get_platform_settings()
        effective_daily_cap = self._platform_service.resolve_effective_daily_limit(
            current_user.daily_limit,
            platform_cfg,
        )

        await enforce_generation_limits(
            user_id=current_user.id,
            settings=self._settings,
            storage=self._storage,
            daily_cap_override=effective_daily_cap,
        )

        scoped_request = request.model_copy(update={"owner_id": current_user.id})
        generated_output, gen_meta = await self._ai_service.generate_skill_package(
            scoped_request,
            max_tokens_override=platform_cfg.max_completion_tokens,
        )
        now = datetime.now(timezone.utc).isoformat()
        skill_id = f"skill_{uuid4().hex[:10]}"
        slug = slugify_skill_name(generated_output.metadata.slug or generated_output.skill_name)

        record = SkillRecord(
            id=skill_id,
            owner_id=current_user.id,
            name=generated_output.skill_name,
            slug=slug,
            category=scoped_request.category.strip(),
            description=generated_output.description,
            objective=scoped_request.objective.strip(),
            status="generated",
            metadata=generated_output.metadata,
            files=generated_output.files,
            generation_metadata=gen_meta,
            created_at=now,
            updated_at=now,
        )

        if scoped_request.save:
            stored = await self._storage.save_skill(record.model_dump())
            return SkillGenerationResponse(saved=True, skill=SkillRecord(**stored))

        return SkillGenerationResponse(saved=False, skill=record)

    async def list_skills(
        self,
        *,
        current_user: UserPublic,
        limit: int = 50,
        offset: int = 0,
        scope: Optional[str] = None,
    ) -> List[SkillRecord]:
        """List skills. Standard users always see their own; admins see own when scope='mine'."""
        if scope == "mine" or current_user.role != "admin":
            owner_filter: Optional[str] = current_user.id
        else:
            owner_filter = None
        rows = await self._storage.list_skills(
            limit=limit,
            offset=offset,
            owner_id=owner_filter,
        )
        return [SkillRecord(**row) for row in rows]

    async def get_skill(self, skill_id: str, *, current_user: UserPublic) -> SkillRecord:
        """Retrieve a single skill package by ID with ownership check."""
        row = await self._storage.get_skill(skill_id)
        if row is None:
            raise NotFoundException(f"Skill '{skill_id}' not found.")
        record = SkillRecord(**row)
        self._assert_access(record, current_user)
        return record

    async def create_manual_skill(
        self,
        payload: SkillDraftCreate,
        *,
        current_user: UserPublic,
    ) -> SkillRecord:
        """Create a manual skill draft record owned by current_user."""
        now = datetime.now(timezone.utc).isoformat()
        skill_id = f"skill_{uuid4().hex[:10]}"
        slug = slugify_skill_name(payload.name)
        record = SkillRecord(
            id=skill_id,
            owner_id=current_user.id,
            name=payload.name.strip(),
            slug=slug,
            category=payload.category.strip(),
            description=payload.description.strip(),
            status=payload.status,
            files=[],
            created_at=now,
            updated_at=now,
        )
        stored = await self._storage.save_skill(record.model_dump())
        return SkillRecord(**stored)

    async def save_full_skill(
        self,
        record: SkillRecord,
        *,
        current_user: UserPublic,
    ) -> SkillRecord:
        """Persist an explicit SkillRecord owned by current_user."""
        scoped = record.model_copy(update={"owner_id": current_user.id})
        stored = await self._storage.save_skill(scoped.model_dump())
        return SkillRecord(**stored)

    async def update_skill(
        self,
        skill_id: str,
        payload: SkillUpdateRequest,
        *,
        current_user: UserPublic,
    ) -> SkillRecord:
        """Update metadata, status, or files of an existing saved skill."""
        existing = await self.get_skill(skill_id, current_user=current_user)
        updated_data = existing.model_dump()

        if payload.name is not None:
            updated_data["name"] = payload.name.strip()
            updated_data["slug"] = slugify_skill_name(payload.name)
        if payload.category is not None:
            updated_data["category"] = payload.category.strip()
        if payload.description is not None:
            updated_data["description"] = payload.description.strip()
        if payload.objective is not None:
            updated_data["objective"] = payload.objective.strip()
        if payload.status is not None:
            updated_data["status"] = payload.status
        elif payload.files is not None and existing.status == "generated":
            updated_data["status"] = "edited"
        if payload.metadata is not None:
            updated_data["metadata"] = payload.metadata.model_dump()
        if payload.files is not None:
            updated_data["files"] = [f.model_dump() for f in payload.files]

        stored = await self._storage.save_skill(updated_data)
        return SkillRecord(**stored)

    async def delete_skill(self, skill_id: str, *, current_user: UserPublic) -> bool:
        """Delete a skill record by ID after verifying ownership."""
        await self.get_skill(skill_id, current_user=current_user)
        deleted = await self._storage.delete_skill(skill_id)
        if not deleted:
            raise NotFoundException(f"Skill '{skill_id}' not found.")
        return True

    async def _check_ai_review_allowed(self, include_ai_review: bool) -> None:
        if not include_ai_review:
            return
        cfg = await self._platform_service.get_platform_settings()
        if not cfg.ai_review_enabled:
            raise ForbiddenException("AI rubric reviews are currently disabled by the administrator.")

    async def evaluate_saved_skill(
        self,
        skill_id: str,
        payload: SkillEvaluationRequest,
        *,
        current_user: UserPublic,
    ) -> SkillEvaluationReport:
        """Evaluate a saved skill package (deterministic checks + optional AI review)."""
        await self._check_ai_review_allowed(payload.include_ai_review)
        skill = await self.get_skill(skill_id, current_user=current_user)
        files = payload.files if payload.files is not None else skill.files
        return await self._ai_service.evaluate_skill_package(
            skill_id=skill.id,
            skill_name=payload.name or skill.name,
            description=payload.description or skill.description,
            files=files,
            include_ai_review=payload.include_ai_review,
            user_id=current_user.id,
        )

    async def evaluate_preview_skill(
        self,
        payload: SkillEvaluationRequest,
        *,
        current_user: UserPublic,
    ) -> SkillEvaluationReport:
        """Evaluate an unsaved skill package preview."""
        await self._check_ai_review_allowed(payload.include_ai_review)
        if not payload.files:
            raise ValidationException("At least one skill file is required for evaluation.")
        return await self._ai_service.evaluate_skill_package(
            skill_id=None,
            skill_name=payload.name or "Unsaved Skill Preview",
            description=payload.description or "",
            files=payload.files,
            include_ai_review=payload.include_ai_review,
            user_id=current_user.id,
        )

    async def export_skill_zip(
        self,
        skill_id: str,
        *,
        current_user: UserPublic,
    ) -> Tuple[str, bytes]:
        """Build a safe in-memory ZIP archive of the skill package."""
        skill = await self.get_skill(skill_id, current_user=current_user)
        if not skill.files:
            raise ValidationException(
                f"Skill '{skill.name}' has no package files to export.",
                details={"skill_id": skill_id},
            )

        root_folder = slugify_skill_name(skill.slug or skill.name)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in skill.files:
                safe_rel = validate_safe_package_path(item.path)
                archive_path = f"{root_folder}/{safe_rel}"
                zf.writestr(archive_path, item.content.encode("utf-8"))

        return f"{root_folder}.zip", buffer.getvalue()
