"""AI service interface and implementation."""

from abc import ABC, abstractmethod
from typing import List, Optional, Tuple

from app.ai.client import FoundryClientProtocol, FoundryClientStatus
from app.ai.prompts.registry import PromptMetadata, PromptRegistry
from app.ai.skill_evaluator import SkillEvaluatorEngine
from app.ai.skill_generator import SkillGeneratorEngine
from app.ai.token_tracker import TokenUsageLogEntry, TokenUsageSummary, TokenUsageTracker
from app.schemas.skill import (
    GeneratedSkillOutput,
    SkillEvaluationReport,
    SkillFile,
    SkillGenerateRequest,
    SkillGenerationMetadata,
)


class AIServiceInterface(ABC):
    """Service-layer contract decoupling application endpoints from AI providers."""

    @abstractmethod
    def get_integration_status(self) -> FoundryClientStatus:
        """Report Azure AI Foundry integration readiness."""

    @abstractmethod
    def list_prompts(self) -> List[PromptMetadata]:
        """List registered prompt templates from the prompt directory."""

    @abstractmethod
    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> TokenUsageSummary:
        """Return tracked token usage metrics."""

    @abstractmethod
    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[TokenUsageLogEntry]:
        """Return recent token usage records."""

    @abstractmethod
    async def generate_skill_package(
        self,
        request: SkillGenerateRequest,
        *,
        max_tokens_override: Optional[int] = None,
    ) -> Tuple[GeneratedSkillOutput, SkillGenerationMetadata]:
        """Generate and validate a complete skill package via Azure AI Foundry."""

    @abstractmethod
    async def evaluate_skill_package(
        self,
        *,
        skill_id: Optional[str],
        skill_name: str,
        description: str,
        files: List[SkillFile],
        include_ai_review: bool = False,
        user_id: Optional[str] = None,
    ) -> SkillEvaluationReport:
        """Run deterministic quality checks and optional AI rubric review."""


class SkillForgeAIService(AIServiceInterface):
    """Implementation wiring FoundryClient, PromptRegistry, TokenUsageTracker, Generator, and Evaluator."""

    def __init__(
        self,
        client: FoundryClientProtocol,
        prompt_registry: PromptRegistry,
        token_tracker: TokenUsageTracker,
        generator_engine: SkillGeneratorEngine,
        evaluator_engine: SkillEvaluatorEngine,
    ) -> None:
        self._client = client
        self._prompt_registry = prompt_registry
        self._token_tracker = token_tracker
        self._generator_engine = generator_engine
        self._evaluator_engine = evaluator_engine

    def get_integration_status(self) -> FoundryClientStatus:
        return self._client.get_status()

    def list_prompts(self) -> List[PromptMetadata]:
        return self._prompt_registry.list_prompts()

    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> TokenUsageSummary:
        return await self._token_tracker.get_summary(user_id=user_id)

    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[TokenUsageLogEntry]:
        return await self._token_tracker.list_logs(
            limit=limit,
            offset=offset,
            user_id=user_id,
        )

    async def generate_skill_package(
        self,
        request: SkillGenerateRequest,
        *,
        max_tokens_override: Optional[int] = None,
    ) -> Tuple[GeneratedSkillOutput, SkillGenerationMetadata]:
        return await self._generator_engine.generate(
            request,
            max_tokens_override=max_tokens_override,
        )

    async def evaluate_skill_package(
        self,
        *,
        skill_id: Optional[str],
        skill_name: str,
        description: str,
        files: List[SkillFile],
        include_ai_review: bool = False,
        user_id: Optional[str] = None,
    ) -> SkillEvaluationReport:
        return await self._evaluator_engine.evaluate(
            skill_id=skill_id,
            skill_name=skill_name,
            description=description,
            files=files,
            include_ai_review=include_ai_review,
            user_id=user_id,
        )
