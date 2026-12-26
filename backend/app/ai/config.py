"""Azure AI Foundry environment configuration model."""

from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import Settings


class FoundryConfig(BaseModel):
    """Typed configuration for Azure AI Foundry client integration."""

    endpoint: str = Field(default="")
    api_key: str = Field(default="", repr=False)
    project_name: str = Field(default="")
    api_version: str = Field(default="2024-05-01-preview")
    default_deployment: str = Field(default="")
    auth_mode: Literal["api_key", "entra_id"] = Field(default="api_key")
    request_timeout_seconds: float = Field(default=45.0)
    max_retries: int = Field(default=2)
    max_completion_tokens: int = Field(default=3500)
    temperature: float = Field(default=0.2)
    token_tracking_enabled: bool = Field(default=True)
    max_prompt_chars: int = Field(default=12000)
    input_cost_per_1k_tokens_usd: float = Field(default=0.0)
    output_cost_per_1k_tokens_usd: float = Field(default=0.0)

    @property
    def is_configured(self) -> bool:
        """Return True when endpoint, deployment, and auth configuration exist."""
        has_endpoint = bool(self.endpoint.strip())
        has_deployment = bool(self.default_deployment.strip())
        if self.auth_mode == "entra_id":
            return has_endpoint and has_deployment
        return has_endpoint and has_deployment and bool(self.api_key.strip())

    def estimate_cost_usd(
        self,
        prompt_tokens: int | None,
        completion_tokens: int | None,
    ) -> float | None:
        """Calculate an estimated USD cost only when token counts were returned."""
        if prompt_tokens is None and completion_tokens is None:
            return None
        in_cost = ((prompt_tokens or 0) / 1000.0) * self.input_cost_per_1k_tokens_usd
        out_cost = ((completion_tokens or 0) / 1000.0) * self.output_cost_per_1k_tokens_usd
        return round(in_cost + out_cost, 6)

    @classmethod
    def from_settings(cls, settings: Settings) -> "FoundryConfig":
        """Build FoundryConfig from centralized application settings."""
        return cls(
            endpoint=settings.azure_ai_foundry_endpoint,
            api_key=settings.azure_ai_foundry_api_key,
            project_name=settings.azure_ai_foundry_project_name,
            api_version=settings.azure_ai_foundry_api_version,
            default_deployment=settings.azure_ai_default_deployment,
            auth_mode=settings.azure_ai_auth_mode,
            request_timeout_seconds=settings.azure_ai_request_timeout_seconds,
            max_retries=settings.azure_ai_max_retries,
            max_completion_tokens=settings.azure_ai_max_completion_tokens,
            temperature=settings.azure_ai_temperature,
            token_tracking_enabled=settings.ai_token_tracking_enabled,
            max_prompt_chars=settings.ai_max_prompt_chars,
            input_cost_per_1k_tokens_usd=settings.ai_input_cost_per_1k_tokens_usd,
            output_cost_per_1k_tokens_usd=settings.ai_output_cost_per_1k_tokens_usd,
        )
