"""Skill generation, evaluation, workspace CRUD, import, duplicate, and ZIP export endpoints."""

from datetime import datetime, timezone
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, Query, Request, Response, status
from pydantic import ValidationError

from app.core.exceptions import ValidationException
from app.schemas.auth import UserPublic
from app.schemas.common import APIResponse, SkillDraftCreate
from app.schemas.skill import (
    SkillDuplicateRequest,
    SkillEvaluationReport,
    SkillEvaluationRequest,
    SkillGenerateRequest,
    SkillGenerationResponse,
    SkillRecord,
    SkillUpdateRequest,
    SkillZipImportRequest,
    slugify_skill_name,
)
from app.services.dependencies import get_current_user, get_skill_service
from app.services.skill_service import SkillService

router = APIRouter(prefix="/skills", tags=["Skills Workspace"])


@router.post(
    "/generate",
    response_model=APIResponse[SkillGenerationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Generate a complete AI skill package via Azure AI Foundry",
)
async def generate_skill(
    payload: SkillGenerateRequest,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillGenerationResponse]:
    """Generate and validate a structured Agent Skill package."""
    result = await skill_service.generate_skill(payload, current_user=current_user)
    return APIResponse(data=result)


@router.post(
    "/evaluate",
    response_model=APIResponse[SkillEvaluationReport],
    summary="Evaluate an unsaved skill package preview",
)
async def evaluate_preview_skill(
    payload: SkillEvaluationRequest,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillEvaluationReport]:
    """Run deterministic structural/security lint and optional AI rubric review on a preview."""
    report = await skill_service.evaluate_preview_skill(payload, current_user=current_user)
    return APIResponse(data=report)


@router.post(
    "/import",
    response_model=APIResponse[SkillRecord],
    status_code=status.HTTP_201_CREATED,
    summary="Import and validate a skill package from a ZIP archive",
)
async def import_skill_package(
    request: Request,
    name: Optional[str] = Query(default=None, max_length=120),
    category: str = Query(default="engineering", max_length=60),
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillRecord]:
    """Import a skill package from either a JSON base64 payload or raw application/zip body."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        raw_json = await request.json()
        try:
            parsed = SkillZipImportRequest.model_validate(raw_json)
        except ValidationError as exc:
            raise ValidationException(
                "Invalid ZIP import request payload.",
                details={"errors": exc.errors()},
            ) from exc
        archive_bytes = skill_service.decode_base64_zip(parsed.archive_base64)
        resolved_name = parsed.name or name
        resolved_category = parsed.category or category
    else:
        archive_bytes = await request.body()
        resolved_name = name
        resolved_category = category

    imported = await skill_service.import_skill_zip(
        archive_bytes,
        current_user=current_user,
        name_override=resolved_name,
        category=resolved_category,
    )
    return APIResponse(data=imported)


@router.get(
    "",
    response_model=APIResponse[List[SkillRecord]],
    summary="List saved skills",
)
async def list_skills(
    limit: int = 50,
    offset: int = 0,
    scope: str | None = None,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[List[SkillRecord]]:
    """List saved skills owned by the current user (pass scope='mine' to force personal view)."""
    items = await skill_service.list_skills(
        current_user=current_user,
        limit=limit,
        offset=offset,
        scope=scope,
    )
    return APIResponse(data=items)


@router.post(
    "",
    response_model=APIResponse[SkillRecord],
    status_code=status.HTTP_201_CREATED,
    summary="Save a skill draft or generated package",
)
async def create_skill(
    payload: SkillDraftCreate,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillRecord]:
    """Persist a skill draft or full skill package owned by the current user."""
    if payload.files or payload.metadata or payload.generation_metadata:
        now = datetime.now(timezone.utc).isoformat()
        record = SkillRecord(
            id=f"skill_{uuid4().hex[:10]}",
            owner_id=current_user.id,
            name=payload.name.strip(),
            slug=slugify_skill_name(payload.name),
            category=payload.category.strip(),
            description=payload.description.strip(),
            objective=payload.objective or "",
            status=payload.status,
            metadata=payload.metadata,
            files=payload.files,
            generation_metadata=payload.generation_metadata,
            created_at=now,
            updated_at=now,
        )
        stored = await skill_service.save_full_skill(record, current_user=current_user)
        return APIResponse(data=stored)

    stored = await skill_service.create_manual_skill(payload, current_user=current_user)
    return APIResponse(data=stored)


@router.get(
    "/{skill_id}",
    response_model=APIResponse[SkillRecord],
    summary="Retrieve a skill package and its files",
)
async def get_skill(
    skill_id: str,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillRecord]:
    """Retrieve a saved skill by ID."""
    skill = await skill_service.get_skill(skill_id, current_user=current_user)
    return APIResponse(data=skill)


@router.put(
    "/{skill_id}",
    response_model=APIResponse[SkillRecord],
    summary="Update a saved skill package",
)
async def update_skill(
    skill_id: str,
    payload: SkillUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillRecord]:
    """Update a saved skill's metadata, description, status, or files."""
    updated = await skill_service.update_skill(
        skill_id, payload, current_user=current_user
    )
    return APIResponse(data=updated)


@router.post(
    "/{skill_id}/duplicate",
    response_model=APIResponse[SkillRecord],
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate an existing skill package into a new editable draft",
)
async def duplicate_skill(
    skill_id: str,
    payload: Optional[SkillDuplicateRequest] = Body(default=None),
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillRecord]:
    """Clone an existing skill package so changes can be tested safely without mutating the original."""
    cloned = await skill_service.duplicate_skill(
        skill_id,
        current_user=current_user,
        new_name=payload.name if payload else None,
    )
    return APIResponse(data=cloned)


@router.post(
    "/{skill_id}/evaluate",
    response_model=APIResponse[SkillEvaluationReport],
    summary="Evaluate a saved skill package",
)
async def evaluate_saved_skill(
    skill_id: str,
    payload: SkillEvaluationRequest,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[SkillEvaluationReport]:
    """Run deterministic quality checks and optional AI rubric review on a saved skill."""
    report = await skill_service.evaluate_saved_skill(
        skill_id, payload, current_user=current_user
    )
    return APIResponse(data=report)


@router.delete(
    "/{skill_id}",
    response_model=APIResponse[dict],
    summary="Delete a saved skill",
)
async def delete_skill(
    skill_id: str,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> APIResponse[dict]:
    """Delete a skill record by ID."""
    await skill_service.delete_skill(skill_id, current_user=current_user)
    return APIResponse(data={"deleted": True, "id": skill_id})


@router.get(
    "/{skill_id}/export",
    summary="Download the generated skill package as a ZIP archive",
)
async def export_skill_zip(
    skill_id: str,
    current_user: UserPublic = Depends(get_current_user),
    skill_service: SkillService = Depends(get_skill_service),
) -> Response:
    """Export a saved skill package as a safe ZIP archive."""
    filename, archive_bytes = await skill_service.export_skill_zip(
        skill_id, current_user=current_user
    )
    return Response(
        content=archive_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
