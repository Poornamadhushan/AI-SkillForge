"""Skill Quality Evaluator combining deterministic linting and optional AI rubric review."""

from datetime import datetime, timezone
import re
from typing import Dict, List, Optional

from pydantic import ValidationError
import yaml

from app.ai.client import FoundryClientProtocol
from app.ai.config import FoundryConfig
from app.ai.prompts.registry import PromptRegistry
from app.ai.skill_generator import _extract_json_object
from app.ai.token_tracker import TokenUsageRecord, TokenUsageTracker
from app.core.exceptions import AIOutputValidationException, AppException
from app.schemas.skill import (
    AISkillReview,
    EvaluationCheck,
    SkillEvaluationReport,
    SkillFile,
    validate_safe_package_path,
)

RECOMMENDED_SECTIONS = [
    ("purpose", "Purpose section"),
    ("activation", "Activation / Triggers section"),
    ("input", "Required Inputs section"),
    ("output", "Expected Outputs section"),
    ("instructions", "Instructions section"),
    ("workflow", "Workflow section"),
    ("constraints", "Constraints section"),
    ("error", "Error Handling section"),
    ("safety", "Safety Guardrails section"),
    ("verification", "Verification Criteria section"),
]

_SECRET_PATTERNS = [
    re.compile(r"BEGIN\s+(RSA|EC|OPENSSH|PRIVATE)\s+KEY", re.IGNORECASE),
    re.compile(r"(api_key|secret_key|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]", re.IGNORECASE),
]

_DANGEROUS_COMMAND_PATTERNS = [
    re.compile(r"\brm\s+-rf\s+/\b"),
    re.compile(r"curl\s+[^|\n]+\|\s*(bash|sh)\b", re.IGNORECASE),
]


class SkillEvaluatorEngine:
    """Evaluates skill packages using deterministic rules and optional AI rubric review."""

    def __init__(
        self,
        *,
        client: FoundryClientProtocol,
        config: FoundryConfig,
        prompt_registry: PromptRegistry,
        token_tracker: TokenUsageTracker,
    ) -> None:
        self._client = client
        self._config = config
        self._prompt_registry = prompt_registry
        self._token_tracker = token_tracker

    def run_deterministic_checks(
        self,
        *,
        skill_name: str,
        files: List[SkillFile],
    ) -> List[EvaluationCheck]:
        """Run zero-cost structural, YAML frontmatter, path, and safety checks."""
        checks: List[EvaluationCheck] = []
        by_path: Dict[str, SkillFile] = {f.path: f for f in files}

        # 1. Required files
        has_skill_md = "SKILL.md" in by_path
        checks.append(
            EvaluationCheck(
                check_id="required_skill_md",
                label="SKILL.md present",
                passed=has_skill_md,
                severity="error",
                message="SKILL.md found at package root." if has_skill_md else "Missing required SKILL.md at package root.",
            )
        )

        has_readme = "README.md" in by_path and len(by_path["README.md"].content.strip()) >= 20
        checks.append(
            EvaluationCheck(
                check_id="required_readme",
                label="README.md present",
                passed=has_readme,
                severity="warning",
                message="README.md provides human-facing documentation." if has_readme else "Missing or trivial README.md.",
            )
        )

        # 2. Safe package paths
        unsafe_paths: List[str] = []
        for f in files:
            try:
                validate_safe_package_path(f.path)
            except ValueError:
                unsafe_paths.append(f.path)

        checks.append(
            EvaluationCheck(
                check_id="safe_paths",
                label="Safe relative file paths",
                passed=len(unsafe_paths) == 0,
                severity="error",
                message="All file paths are safe relative package paths."
                if not unsafe_paths
                else f"Unsafe paths detected: {', '.join(unsafe_paths)}",
            )
        )

        # 3. YAML frontmatter check
        yaml_valid = False
        body_text = ""
        if has_skill_md:
            raw = by_path["SKILL.md"].content.strip()
            if raw.startswith("---"):
                parts = raw.split("---", 2)
                if len(parts) >= 3:
                    try:
                        parsed = yaml.safe_load(parts[1])
                        if (
                            isinstance(parsed, dict)
                            and str(parsed.get("name", "")).strip()
                            and str(parsed.get("description", "")).strip()
                        ):
                            yaml_valid = True
                        body_text = parts[2]
                    except yaml.YAMLError:
                        yaml_valid = False
        checks.append(
            EvaluationCheck(
                check_id="yaml_frontmatter",
                label="Valid YAML frontmatter",
                passed=yaml_valid,
                severity="error",
                message="SKILL.md contains valid YAML frontmatter with name and description."
                if yaml_valid
                else "SKILL.md frontmatter is missing, invalid YAML, or lacks name/description.",
            )
        )

        # 4. Recommended sections
        body_lower = body_text.lower()
        missing_sections = [
            label for token, label in RECOMMENDED_SECTIONS if token not in body_lower
        ]
        checks.append(
            EvaluationCheck(
                check_id="skill_sections",
                label="Complete Agent Skill sections",
                passed=len(missing_sections) == 0,
                severity="warning",
                message="All 10 core Agent Skill sections are present."
                if not missing_sections
                else f"Missing recommended sections: {', '.join(missing_sections)}",
            )
        )

        # 5. Secret & dangerous command scan across all files
        security_hits: List[str] = []
        for f in files:
            for pattern in _SECRET_PATTERNS:
                if pattern.search(f.content):
                    security_hits.append(f"{f.path}: potential hardcoded secret")
            for pattern in _DANGEROUS_COMMAND_PATTERNS:
                if pattern.search(f.content):
                    security_hits.append(f"{f.path}: risky shell command pattern")

        checks.append(
            EvaluationCheck(
                check_id="security_scan",
                label="Static secret & unsafe-command scan",
                passed=len(security_hits) == 0,
                severity="error",
                message=f"No secret leaks or dangerous shell directives detected in {skill_name}."
                if not security_hits
                else "; ".join(security_hits),
            )
        )

        return checks

    async def evaluate(
        self,
        *,
        skill_id: Optional[str],
        skill_name: str,
        description: str,
        files: List[SkillFile],
        include_ai_review: bool = False,
        user_id: Optional[str] = None,
    ) -> SkillEvaluationReport:
        """Run deterministic lint checks and optional AI rubric review."""
        checks = self.run_deterministic_checks(skill_name=skill_name, files=files)
        total = len(checks)
        passed_count = sum(1 for c in checks if c.passed)
        has_errors = any((not c.passed) and c.severity == "error" for c in checks)

        # Weight error checks heavier than warnings
        score = 100
        for c in checks:
            if not c.passed:
                score -= 22 if c.severity == "error" else 10
        deterministic_score = max(0, min(100, score))

        ai_review: Optional[AISkillReview] = None
        if include_ai_review:
            ai_review = await self._run_ai_review(
                skill_name=skill_name,
                description=description,
                files=files,
                user_id=user_id,
            )

        if has_errors or deterministic_score < 60:
            overall_status = "fail"
        elif deterministic_score < 90 or (ai_review and ai_review.overall_score < 75):
            overall_status = "needs_improvement"
        else:
            overall_status = "pass"

        return SkillEvaluationReport(
            skill_id=skill_id,
            skill_name=skill_name,
            overall_status=overall_status,
            deterministic_score=deterministic_score,
            checks_passed=passed_count,
            checks_total=total,
            checks=checks,
            ai_review=ai_review,
            evaluated_at=datetime.now(timezone.utc).isoformat(),
        )

    async def _run_ai_review(
        self,
        *,
        skill_name: str,
        description: str,
        files: List[SkillFile],
        user_id: Optional[str],
    ) -> AISkillReview:
        template = self._prompt_registry.get_prompt("skill_evaluator")
        skill_md = next((f.content for f in files if f.path == "SKILL.md"), "")
        file_list = ", ".join(f.path for f in files) or "(none)"

        prompt = template.content.format(
            skill_name=skill_name,
            description=description,
            file_list=file_list,
            skill_md_content=skill_md[: self._config.max_prompt_chars - 1200],
        )

        try:
            result = await self._client.invoke_chat_completion(
                system_prompt="You are AI SkillForge Quality Reviewer. Return strictly valid JSON.",
                user_prompt=prompt,
                response_format="json_object",
                metadata={"prompt_name": "skill_evaluator", "request_type": "skill_evaluation"},
            )
        except AppException as exc:
            await self._token_tracker.record(
                TokenUsageRecord(
                    user_id=user_id,
                    deployment=self._config.default_deployment or "unconfigured",
                    prompt_name="skill_evaluator",
                    request_type="skill_evaluation",
                    status="failed",
                    skill_name=skill_name[:120],
                    error_code=exc.code,
                    error_message=exc.message[:500],
                )
            )
            raise

        est_cost = self._config.estimate_cost_usd(
            result.prompt_tokens,
            result.completion_tokens,
        )
        await self._token_tracker.record(
            TokenUsageRecord(
                user_id=user_id,
                deployment=result.deployment,
                prompt_name="skill_evaluator",
                request_type="skill_evaluation",
                status="success",
                skill_name=skill_name[:120],
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=est_cost,
                latency_ms=result.latency_ms,
            )
        )

        raw = _extract_json_object(result.content)
        try:
            return AISkillReview(
                overall_score=int(raw["overall_score"]),
                clarity_score=int(raw["clarity_score"]),
                determinism_score=int(raw["determinism_score"]),
                safety_score=int(raw["safety_score"]),
                testability_score=int(raw["testability_score"]),
                strengths=[str(x) for x in raw.get("strengths", [])],
                issues=[str(x) for x in raw.get("issues", [])],
                recommendations=[str(x) for x in raw.get("recommendations", [])],
                deployment=result.deployment,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=est_cost,
            )
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise AIOutputValidationException(
                "AI evaluator returned malformed review JSON.",
                details={"reason": str(exc)},
            ) from exc
