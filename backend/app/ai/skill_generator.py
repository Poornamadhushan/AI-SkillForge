"""AI Skill Generation Engine orchestrating prompts, Foundry inference, validation, and usage tracking."""

from datetime import datetime, timezone
import json
import re
from typing import Tuple

from pydantic import ValidationError

from app.ai.client import FoundryClientProtocol, FoundryCompletionResult
from app.ai.config import FoundryConfig
from app.ai.prompts.registry import PromptRegistry
from app.ai.token_tracker import TokenUsageRecord, TokenUsageTracker
from app.core.exceptions import AIOutputValidationException, AppException, ValidationException
from app.core.logging import get_logger
from app.schemas.skill import (
    GeneratedSkillOutput,
    SkillGenerateRequest,
    SkillGenerationMetadata,
    slugify_skill_name,
)

logger = get_logger(__name__)

_CODE_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*\n(.*?)\n```$", re.DOTALL | re.IGNORECASE)


def _extract_json_object(raw_text: str) -> dict:
    """Parse JSON from model output, stripping optional markdown code fences safely."""
    cleaned = raw_text.strip()
    fence_match = _CODE_FENCE_PATTERN.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Attempt recovery only if surrounding prose wraps a single JSON object
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            try:
                parsed = json.loads(cleaned[first_brace : last_brace + 1])
            except json.JSONDecodeError:
                raise AIOutputValidationException(
                    "Model returned malformed JSON that could not be parsed.",
                    details={"parse_error": str(exc)},
                ) from exc
        else:
            raise AIOutputValidationException(
                "Model did not return a valid JSON object.",
                details={"parse_error": str(exc)},
            ) from exc

    if not isinstance(parsed, dict):
        raise AIOutputValidationException(
            "Model response root must be a JSON object.",
            details={"received_type": type(parsed).__name__},
        )
    return parsed


class SkillGeneratorEngine:
    """Generates and validates reusable Agent Skill packages via Azure AI Foundry."""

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

    def _render_blueprint_prompt(self, request: SkillGenerateRequest) -> Tuple[str, str]:
        template = self._prompt_registry.get_prompt("skill_blueprint")
        skill_slug = slugify_skill_name(request.name)
        capabilities_text = ", ".join(request.capabilities) if request.capabilities else "Infer minimal necessary capabilities from objective"

        rendered = template.content.format(
            skill_name=request.name.strip(),
            skill_slug=skill_slug,
            category=request.category.strip(),
            objective=request.objective.strip(),
            description=request.description.strip(),
            target_environment=request.target_environment.strip() or "Generic AI Agent",
            capabilities=capabilities_text,
            input_requirements=request.input_requirements.strip() or "Specify clear structured inputs",
            expected_output_format=request.expected_output_format.strip() or "Specify deterministic structured outputs",
            constraints=request.constraints.strip() or "Keep instructions deterministic, verifiable, and safe",
            security_requirements=request.security_requirements.strip() or "Prevent secret exposure, path traversal, and unsafe execution",
            instructions_style=request.instructions_style,
        )

        if len(rendered) > self._config.max_prompt_chars:
            raise ValidationException(
                f"Rendered prompt exceeds maximum allowed length ({self._config.max_prompt_chars} chars). Please shorten the description or constraints.",
                details={
                    "prompt_chars": len(rendered),
                    "max_prompt_chars": self._config.max_prompt_chars,
                },
            )
        return rendered, template.version

    async def _log(
        self,
        request: SkillGenerateRequest,
        *,
        status: str,
        deployment: str,
        result: FoundryCompletionResult | None = None,
        estimated_cost: float | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        await self._token_tracker.record(
            TokenUsageRecord(
                user_id=request.owner_id,
                deployment=deployment,
                prompt_name="skill_blueprint",
                request_type="skill_generation",
                status=status,
                skill_name=request.name[:120],
                prompt_tokens=result.prompt_tokens if result else None,
                completion_tokens=result.completion_tokens if result else None,
                total_tokens=result.total_tokens if result else None,
                estimated_cost_usd=estimated_cost,
                latency_ms=result.latency_ms if result else None,
                error_code=error_code,
                error_message=(error_message or "")[:500] or None,
            )
        )

    async def generate(
        self,
        request: SkillGenerateRequest,
        *,
        max_tokens_override: int | None = None,
    ) -> Tuple[GeneratedSkillOutput, SkillGenerationMetadata]:
        """Execute Azure AI Foundry generation and validate the returned skill package.

        Every attempt that reaches the AI layer is logged (success or failure) so admins
        can troubleshoot. Token counts are recorded only when the model returns them.
        """
        user_prompt, prompt_version = self._render_blueprint_prompt(request)
        deployment_label = self._config.default_deployment or "unconfigured"
        effective_max_tokens = max_tokens_override or self._config.max_completion_tokens

        system_prompt = (
            "You are AI SkillForge, a specialized Agent Skill engineering assistant. "
            "You must output strictly valid JSON conforming to the requested schema."
        )

        try:
            result: FoundryCompletionResult = await self._client.invoke_chat_completion(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                max_tokens=effective_max_tokens,
                response_format="json_object",
                metadata={"prompt_name": "skill_blueprint", "request_type": "skill_generation"},
            )
        except AppException as exc:
            await self._log(
                request,
                status="failed",
                deployment=deployment_label,
                error_code=exc.code,
                error_message=exc.message,
            )
            raise

        estimated_cost = self._config.estimate_cost_usd(
            result.prompt_tokens,
            result.completion_tokens,
        )

        try:
            raw_payload = _extract_json_object(result.content)
            try:
                validated_output = GeneratedSkillOutput.model_validate(raw_payload)
            except ValidationError as exc:
                logger.warning("Generated skill package failed schema validation: %s", exc.errors())
                raise AIOutputValidationException(
                    "Generated skill package failed structural validation. Please retry generation.",
                    details={"validation_errors": exc.errors()},
                ) from exc
        except AIOutputValidationException as exc:
            await self._log(
                request,
                status="failed",
                deployment=result.deployment,
                result=result,
                estimated_cost=estimated_cost,
                error_code=exc.code,
                error_message=exc.message,
            )
            raise

        await self._log(
            request,
            status="success",
            deployment=result.deployment,
            result=result,
            estimated_cost=estimated_cost,
        )

        gen_meta = SkillGenerationMetadata(
            provider="azure_ai_foundry",
            deployment=result.deployment,
            model=result.model,
            prompt_name="skill_blueprint",
            prompt_version=prompt_version,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            total_tokens=result.total_tokens,
            estimated_cost_usd=estimated_cost,
            cost_is_estimate=True,
            latency_ms=result.latency_ms,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        return validated_output, gen_meta
