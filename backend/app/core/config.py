"""Application configuration management powered by Pydantic Settings."""

from functools import lru_cache
import secrets
from typing import List, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ephemeral per-process fallback secret for local development when AUTH_SECRET_KEY is unset.
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="AI SkillForge API")
    app_env: Literal["development", "staging", "production", "test"] = Field(
        default="development"
    )
    app_version: str = Field(default="0.3.0")
    debug: bool = Field(default=True)
    api_v1_prefix: str = Field(default="/api/v1")

    # Server
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # Logging
    log_level: str = Field(default="INFO")
    log_format: Literal["text", "json"] = Field(default="text")

    # Authentication & RBAC
    auth_secret_key: str = Field(default="")
    auth_algorithm: str = Field(default="HS256")
    auth_token_expire_minutes: int = Field(default=480, ge=5, le=10080)

    # Public URLs for OAuth 2.0 Redirects
    frontend_base_url: str = Field(default="http://127.0.0.1:5173")
    backend_public_url: str = Field(default="http://127.0.0.1:8000")

    # Social OAuth 2.0 / OIDC Providers (Google, GitHub, LinkedIn)
    oauth_google_client_id: str = Field(default="")
    oauth_google_client_secret: str = Field(default="")
    oauth_github_client_id: str = Field(default="")
    oauth_github_client_secret: str = Field(default="")
    oauth_linkedin_client_id: str = Field(default="")
    oauth_linkedin_client_secret: str = Field(default="")

    # Rate Limiting & App-Level Budget Guardrails (not Azure billing enforcement)
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_generate_requests: int = Field(default=10, ge=1, le=1000)
    rate_limit_generate_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_daily_generation_cap_per_user: int = Field(default=50, ge=1, le=10000)

    # Storage
    storage_backend: Literal["sqlite", "cosmos"] = Field(default="sqlite")
    sqlite_db_path: str = Field(default="./data/skillforge.db")

    # Azure Cosmos DB (interface foundation only; no auto-provisioning)
    cosmos_endpoint: str = Field(default="")
    cosmos_key: str = Field(default="")
    cosmos_database: str = Field(default="skillforge")
    cosmos_container: str = Field(default="items")

    # Azure AI Foundry
    azure_ai_foundry_endpoint: str = Field(default="")
    azure_ai_foundry_api_key: str = Field(default="")
    azure_ai_foundry_project_name: str = Field(default="")
    azure_ai_foundry_api_version: str = Field(default="2024-05-01-preview")
    azure_ai_default_deployment: str = Field(default="")
    azure_ai_auth_mode: Literal["api_key", "entra_id"] = Field(default="api_key")
    azure_ai_request_timeout_seconds: float = Field(default=45.0, ge=5.0, le=180.0)
    azure_ai_max_retries: int = Field(default=2, ge=0, le=5)
    azure_ai_max_completion_tokens: int = Field(default=3500, ge=256, le=16000)
    azure_ai_temperature: float = Field(default=0.2, ge=0.0, le=1.0)

    # Token usage & cost estimates
    ai_token_tracking_enabled: bool = Field(default=True)
    ai_max_prompt_chars: int = Field(default=12000, ge=500, le=64000)
    ai_input_cost_per_1k_tokens_usd: float = Field(default=0.0, ge=0.0)
    ai_output_cost_per_1k_tokens_usd: float = Field(default=0.0, ge=0.0)

    def get_effective_auth_secret(self) -> str:
        """Return configured AUTH_SECRET_KEY or an ephemeral development fallback."""
        if self.auth_secret_key.strip():
            return self.auth_secret_key.strip()
        if self.app_env == "production":
            raise ValueError("AUTH_SECRET_KEY must be configured in production.")
        return _DEV_EPHEMERAL_SECRET


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
