"""Domain service for generating, evaluating, importing, duplicating, and exporting skill packages."""

import base64
import binascii
from datetime import datetime, timezone
import io
from typing import Dict, List, Optional, Tuple
from uuid import uuid4
import zipfile

import yaml

from app.ai.service import AIServiceInterface
from app.core.config import Settings
from app.core.exceptions import ForbiddenException, NotFoundException, ValidationException
from app.core.rate_limit import enforce_evaluation_limits, enforce_generation_limits
from app.db.base import StorageAdapter
from app.schemas.auth import UserPublic
from app.schemas.common import SkillDraftCreate
from app.schemas.skill import (
    SkillEvaluationReport,
    SkillEvaluationRequest,
    SkillFile,
    SkillGenerateRequest,
    SkillGenerationResponse,
    SkillPackageMetadata,
    SkillRecord,
    SkillUpdateRequest,
    slugify_skill_name,
    validate_safe_package_path,
    validate_skill_md_content,
)
from app.services.platform_service import PlatformService

MAX_IMPORT_ZIP_BYTES = 2 * 1024 * 1024  # 2 MB compressed
MAX_IMPORT_UNCOMPRESSED_BYTES = 5 * 1024 * 1024  # 5 MB uncompressed
MAX_IMPORT_FILE_COUNT = 15
MAX_COMPRESSION_RATIO = 100

_EXTENSION_LANGUAGE_MAP = {
    ".md": "markdown",
    ".py": "python",
    ".ts": "typescript",
    ".js": "javascript",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".sh": "bash",
    ".ps1": "powershell",
}


def _guess_language(path: str) -> str:
    lower = path.lower()
    for ext, lang in _EXTENSION_LANGUAGE_MAP.items():
        if lower.endswith(ext):
            return lang
    return "text"


class SkillService:
    """Orchestrates skill generation, evaluation, ownership-scoped CRUD, import, clone, and ZIP export."""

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

    async def duplicate_skill(
        self,
        skill_id: str,
        *,
        current_user: UserPublic,
        new_name: Optional[str] = None,
    ) -> SkillRecord:
        """Clone an accessible skill package into a fresh editable draft owned by current_user."""
        source = await self.get_skill(skill_id, current_user=current_user)
        now = datetime.now(timezone.utc).isoformat()
        resolved_name = (new_name.strip() if new_name else f"{source.name} (Copy)")[:120]
        new_slug = slugify_skill_name(resolved_name)

        cloned_meta = (
            source.metadata.model_copy(update={"slug": new_slug})
            if source.metadata
            else None
        )

        cloned = SkillRecord(
            id=f"skill_{uuid4().hex[:10]}",
            owner_id=current_user.id,
            name=resolved_name,
            slug=new_slug,
            category=source.category,
            description=source.description,
            objective=source.objective,
            status="draft",
            metadata=cloned_meta,
            files=[f.model_copy() for f in source.files],
            generation_metadata=None,
            created_at=now,
            updated_at=now,
        )
        stored = await self._storage.save_skill(cloned.model_dump())
        return SkillRecord(**stored)

    def decode_base64_zip(self, archive_base64: str) -> bytes:
        """Decode a base64 ZIP string safely."""
        cleaned = archive_base64.strip()
        if "," in cleaned and cleaned.lower().startswith("data:"):
            cleaned = cleaned.split(",", 1)[1]
        try:
            return base64.b64decode(cleaned, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValidationException("Invalid base64 ZIP archive payload.") from exc

    async def import_skill_zip(
        self,
        archive_bytes: bytes,
        *,
        current_user: UserPublic,
        name_override: Optional[str] = None,
        category: str = "engineering",
    ) -> SkillRecord:
        """Safely unpack, validate against zip-bombs/traversal, lint SKILL.md, and save a skill ZIP."""
        if not archive_bytes:
            raise ValidationException("Uploaded ZIP archive is empty.")
        if len(archive_bytes) > MAX_IMPORT_ZIP_BYTES:
            raise ValidationException(
                f"ZIP archive exceeds maximum allowed size ({MAX_IMPORT_ZIP_BYTES} bytes)."
            )

        try:
            zf_ctx = zipfile.ZipFile(io.BytesIO(archive_bytes), mode="r")
        except zipfile.BadZipFile as exc:
            raise ValidationException("Uploaded file is not a valid ZIP archive.") from exc

        with zf_ctx as zf:
            file_infos = [info for info in zf.infolist() if not info.is_dir()]
            if not file_infos:
                raise ValidationException("ZIP archive contains no files.")
            if len(file_infos) > MAX_IMPORT_FILE_COUNT:
                raise ValidationException(
                    f"ZIP archive contains too many files (max {MAX_IMPORT_FILE_COUNT})."
                )

            total_uncompressed = 0
            raw_entries: List[Tuple[str, str]] = []

            for info in file_infos:
                if info.flag_bits & 0x1:
                    raise ValidationException("Encrypted ZIP entries are not supported.")
                # Reject Unix symlinks inside archives
                unix_mode = (info.external_attr >> 16) & 0o170000
                if unix_mode == 0o120000:
                    raise ValidationException("Symbolic links inside ZIP archives are prohibited.")
                if info.file_size > 100_000:
                    raise ValidationException(
                        f"File '{info.filename}' exceeds 100,000-byte per-file limit."
                    )
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_IMPORT_UNCOMPRESSED_BYTES:
                    raise ValidationException("Uncompressed ZIP contents exceed 5 MB safety limit.")
                if info.compress_size > 0 and (info.file_size / info.compress_size) > MAX_COMPRESSION_RATIO:
                    raise ValidationException(
                        "Suspicious compression ratio detected in ZIP archive."
                    )

                norm_name = info.filename.replace("\\", "/").strip().lstrip("/")
                if not norm_name or norm_name.startswith("__MACOSX/") or norm_name.endswith(".DS_Store"):
                    continue

                raw_bytes = zf.read(info)
                try:
                    text_content = raw_bytes.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValidationException(
                        f"File '{info.filename}' must be UTF-8 encoded text."
                    ) from exc
                if not text_content.strip():
                    raise ValidationException(f"File '{info.filename}' cannot be empty.")
                raw_entries.append((norm_name, text_content))

        if not raw_entries:
            raise ValidationException("No valid skill package files found in ZIP archive.")

        # Strip single top-level wrapper folder (e.g., 'my-skill/SKILL.md' -> 'SKILL.md') if uniform
        first_segments = {
            path.split("/", 1)[0] for path, _ in raw_entries if "/" in path
        }
        all_nested = all("/" in path for path, _ in raw_entries)
        if (
            all_nested
            and len(first_segments) == 1
            and next(iter(first_segments)) not in ("references", "examples", "scripts")
        ):
            prefix = f"{next(iter(first_segments))}/"
            normalized_entries = [(p[len(prefix) :], c) for p, c in raw_entries]
        else:
            normalized_entries = raw_entries

        files_by_path: Dict[str, SkillFile] = {}
        for rel_path, content in normalized_entries:
            try:
                safe_path = validate_safe_package_path(rel_path)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            if safe_path in files_by_path:
                raise ValidationException(f"Duplicate file path '{safe_path}' in ZIP archive.")
            files_by_path[safe_path] = SkillFile(
                path=safe_path,
                content=content,
                language=_guess_language(safe_path),
                description=f"Imported from ZIP ({safe_path})",
            )

        if "SKILL.md" not in files_by_path:
            raise ValidationException("Imported ZIP archive must contain 'SKILL.md' at the package root.")

        skill_md_text = files_by_path["SKILL.md"].content
        try:
            validate_skill_md_content(skill_md_text)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        parts = skill_md_text.strip().split("---", 2)
        frontmatter = yaml.safe_load(parts[1]) or {}
        parsed_name = str(frontmatter.get("name") or "Imported Skill").strip()
        parsed_desc = str(frontmatter.get("description") or "Imported skill package.").strip()

        final_name = (name_override.strip() if name_override else parsed_name)[:120]
        if len(final_name) < 2:
            final_name = "Imported Skill"
        if len(parsed_desc) < 4:
            parsed_desc = f"Imported Agent Skill package for {final_name}."
        final_slug = slugify_skill_name(final_name)

        if "README.md" not in files_by_path:
            files_by_path["README.md"] = SkillFile(
                path="README.md",
                language="markdown",
                description="Generated overview for imported skill.",
                content=f"# {final_name}\n\n{parsed_desc}\n",
            )

        now = datetime.now(timezone.utc).isoformat()
        record = SkillRecord(
            id=f"skill_{uuid4().hex[:10]}",
            owner_id=current_user.id,
            name=final_name,
            slug=final_slug,
            category=category.strip() or "engineering",
            description=parsed_desc[:3500],
            objective=parsed_desc[:300],
            status="edited",
            metadata=SkillPackageMetadata(slug=final_slug),
            files=list(files_by_path.values()),
            generation_metadata=None,
            created_at=now,
            updated_at=now,
        )
        stored = await self._storage.save_skill(record.model_dump())
        return SkillRecord(**stored)

    async def delete_skill(self, skill_id: str, *, current_user: UserPublic) -> bool:
        """Delete a skill record by ID after verifying ownership."""
        await self.get_skill(skill_id, current_user=current_user)
        deleted = await self._storage.delete_skill(skill_id)
        if not deleted:
            raise NotFoundException(f"Skill '{skill_id}' not found.")
        return True

    async def _enforce_ai_review_policy(
        self,
        *,
        include_ai_review: bool,
        current_user: UserPublic,
    ) -> None:
        if not include_ai_review:
            return
        cfg = await self._platform_service.get_platform_settings()
        if not cfg.ai_review_enabled:
            raise ForbiddenException(
                "AI rubric reviews are currently disabled by the administrator."
            )
        await enforce_evaluation_limits(
            user_id=current_user.id,
            settings=self._settings,
            storage=self._storage,
        )

    async def evaluate_saved_skill(
        self,
        skill_id: str,
        payload: SkillEvaluationRequest,
        *,
        current_user: UserPublic,
    ) -> SkillEvaluationReport:
        """Evaluate a saved skill package (deterministic checks + optional rate-limited AI review)."""
        await self._enforce_ai_review_policy(
            include_ai_review=payload.include_ai_review,
            current_user=current_user,
        )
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
        await self._enforce_ai_review_policy(
            include_ai_review=payload.include_ai_review,
            current_user=current_user,
        )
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
