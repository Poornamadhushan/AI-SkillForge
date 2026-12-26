"""Azure AI Foundry integration architecture and abstractions."""

from app.ai.client import (
    AzureFoundryClient,
    FoundryClientProtocol,
    FoundryClientStatus,
    FoundryCompletionResult,
)
from app.ai.config import FoundryConfig
from app.ai.service import AIServiceInterface, SkillForgeAIService
from app.ai.skill_evaluator import SkillEvaluatorEngine
from app.ai.skill_generator import SkillGeneratorEngine
from app.ai.token_tracker import (
    TokenUsageLogEntry,
    TokenUsageRecord,
    TokenUsageSummary,
    TokenUsageTracker,
)

__all__ = [
    "AIServiceInterface",
    "AzureFoundryClient",
    "FoundryClientProtocol",
    "FoundryClientStatus",
    "FoundryCompletionResult",
    "FoundryConfig",
    "SkillEvaluatorEngine",
    "SkillForgeAIService",
    "SkillGeneratorEngine",
    "TokenUsageLogEntry",
    "TokenUsageRecord",
    "TokenUsageSummary",
    "TokenUsageTracker",
]
