"""Application configuration management powered by Pydantic Settings."""

from functools import lru_cache
import json
import os
import secrets
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Ephemeral per-process fallback secret for local development when AUTH_SECRET_KEY is unset.
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(32)

_WEAK_SECRET_VALUES = {
    "changeme",
    "secret",
    "password",
    "development",
    "your-secret-key",
    "replace-me",
}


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
    app_version: str = Field(default="0.4.0")
    debug: bool = Field(default=False)
    api_v1_prefix: str = Field(default="/api/v1")
    enable_api_docs: Optional[bool] = Field(default=None)

    # Server & HTTP Transport Security
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)
    cors_origins: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    allowed_hosts: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: ["*"]
    )
    trust_proxy_headers: bool = Field(default=False)
    max_request_body_bytes: int = Field(default=1_048_576, ge=16_384, le=52_428_800)
    hsts_max_age_seconds: int = Field(default=31_536_000, ge=0)

    # Logging
    log_level: str = Field(default="INFO")
    log_format: Literal["text", "json"] = Field(default="text")

    # Authentication, RBAC & Admin Bootstrap Protection
    auth_secret_key: str = Field(default="")
    auth_algorithm: str = Field(default="HS256")
    auth_token_expire_minutes: int = Field(default=480, ge=5, le=10080)
    admin_bootstrap_emails: Annotated[List[str], NoDecode] = Field(
        default_factory=list
    )
    allow_first_user_admin: bool = Field(default=True)

    # Public URLs for OAuth 2.0 Redirects
    frontend_base_url: str = Field(default="http://127.0.0.1:5173")
    backend_public_url: str = Field(default="http://127.0.0.1:8000")

    # Social OAuth 2.0 / OIDC Providers (Google, GitHub, LinkedIn)
    oauth_active_providers: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: ["google", "github", "linkedin"]
    )
    oauth_google_client_id: str = Field(default="")
    oauth_google_client_secret: str = Field(default="")
    oauth_github_client_id: str = Field(default="")
    oauth_github_client_secret: str = Field(default="")
    oauth_linkedin_client_id: str = Field(default="")
    oauth_linkedin_client_secret: str = Field(default="")

    # Rate Limiting & App-Level Budget Guardrails (not Azure billing enforcement)
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_auth_requests: int = Field(default=12, ge=1, le=1000)
    rate_limit_auth_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_generate_requests: int = Field(default=10, ge=1, le=1000)
    rate_limit_generate_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_daily_generation_cap_per_user: int = Field(default=50, ge=1, le=10000)
    rate_limit_evaluate_requests: int = Field(default=15, ge=1, le=1000)
    rate_limit_evaluate_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_daily_evaluation_cap_per_user: int = Field(default=50, ge=1, le=10000)

    # Storage
    storage_backend: Literal["sqlite", "cosmos"] = Field(default="sqlite")
    sqlite_db_path: str = Field(default="./data/skillforge.db")

    # Azure Cosmos DB
    cosmos_endpoint: str = Field(default="")
    cosmos_key: str = Field(default="")
    cosmos_auth_mode: Literal["key", "entra_id"] = Field(default="key")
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

    @field_validator("enable_api_docs", mode="before")
    @classmethod
    def parse_optional_bool(cls, value: Any) -> Any:
        """Allow empty string in .env files to mean unset (None)."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator(
        "cors_origins",
        "allowed_hosts",
        "admin_bootstrap_emails",
        "oauth_active_providers",
        mode="before",
    )
    @classmethod
    def parse_string_list(cls, value: Any) -> Any:
        """Accept either JSON arrays or comma-separated strings in environment files."""
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return [str(x).strip() for x in parsed if str(x).strip()]
                except json.JSONDecodeError:
                    pass
            return [part.strip() for part in raw.split(",") if part.strip()]
        return value

    @model_validator(mode="after")
    def apply_vercel_production_url_defaults(self) -> "Settings":
        """Auto-populate public HTTPS URLs and CORS origin from Vercel system env when unset."""
        vercel_prod_host = (
            os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL") or ""
        ).strip()
        if not vercel_prod_host:
            return self
        https_origin = (
            vercel_prod_host
            if vercel_prod_host.startswith("https://")
            else f"https://{vercel_prod_host}"
        ).rstrip("/")
        if self.frontend_base_url in ("http://127.0.0.1:5173", "http://localhost:5173"):
            self.frontend_base_url = https_origin
        if self.backend_public_url in ("http://127.0.0.1:8000", "http://localhost:8000"):
            self.backend_public_url = https_origin
        if https_origin not in self.cors_origins:
            self.cors_origins = [
                o
                for o in self.cors_origins
                if "127.0.0.1" not in o and "localhost" not in o
            ] + [https_origin]
        return self

    def should_enable_api_docs(self) -> bool:
        """Disable Swagger/ReDoc automatically in production unless explicitly enabled."""
        if self.enable_api_docs is not None:
            return self.enable_api_docs
        return self.app_env != "production"

    def get_normalized_bootstrap_emails(self) -> set[str]:
        """Return normalized lowercase set of emails authorized for initial admin bootstrap."""
        return {email.strip().lower() for email in self.admin_bootstrap_emails if email.strip()}

    def get_effective_auth_secret(self) -> str:
        """Return configured AUTH_SECRET_KEY or an ephemeral development fallback."""
        cleaned = self.auth_secret_key.strip()
        if self.app_env == "production":
            if not cleaned:
                raise ValueError("AUTH_SECRET_KEY must be configured in production.")
            if len(cleaned) < 32 or cleaned.lower() in _WEAK_SECRET_VALUES:
                raise ValueError(
                    "AUTH_SECRET_KEY must be at least 32 characters of strong random entropy in production."
                )
            return cleaned
        if cleaned:
            return cleaned
        return _DEV_EPHEMERAL_SECRET

    def validate_production_guardrails(self) -> None:
        """Enforce mandatory startup security invariants when APP_ENV=production."""
        if self.app_env != "production":
            return
        self.get_effective_auth_secret()
        if "*" in self.cors_origins:
            raise ValueError(
                "Wildcard '*' in CORS_ORIGINS is prohibited in production when credentials are allowed."
            )

    def evaluate_production_readiness(self) -> Dict[str, Any]:
        """Build an actionable production readiness & security checklist for administrators."""
        checks: List[Dict[str, Any]] = []

        def add_check(check_id: str, label: str, status: str, detail: str) -> None:
            checks.append(
                {
                    "id": check_id,
                    "label": label,
                    "status": status,  # "pass" | "warning" | "fail"
                    "detail": detail,
                }
            )

        secret = self.auth_secret_key.strip()
        if len(secret) >= 32 and secret.lower() not in _WEAK_SECRET_VALUES:
            add_check("auth_secret", "JWT Signing Secret Strength", "pass", "Strong AUTH_SECRET_KEY (>= 32 chars) is configured.")
        else:
            add_check(
                "auth_secret",
                "JWT Signing Secret Strength",
                "fail",
                "Set AUTH_SECRET_KEY to a strong random 64-character secret before going live.",
            )

        if self.app_env == "production" and not self.debug:
            add_check("app_env", "Production Environment & Debug Mode", "pass", "APP_ENV=production with DEBUG=false.")
        else:
            add_check(
                "app_env",
                "Production Environment & Debug Mode",
                "warning",
                f"Currently running APP_ENV={self.app_env}, DEBUG={self.debug}. Set APP_ENV=production and DEBUG=false for production.",
            )

        https_urls = self.frontend_base_url.startswith("https://") and self.backend_public_url.startswith("https://")
        if https_urls:
            add_check("https_urls", "HTTPS Public URLs", "pass", "FRONTEND_BASE_URL and BACKEND_PUBLIC_URL use HTTPS.")
        else:
            add_check(
                "https_urls",
                "HTTPS Public URLs",
                "warning" if self.app_env != "production" else "fail",
                "Configure HTTPS domains for FRONTEND_BASE_URL and BACKEND_PUBLIC_URL.",
            )

        has_wildcard_cors = "*" in self.cors_origins
        has_localhost_cors = any("localhost" in o or "127.0.0.1" in o for o in self.cors_origins)
        if not has_wildcard_cors and not has_localhost_cors and len(self.cors_origins) > 0:
            add_check("cors_policy", "CORS Origin Lockdown", "pass", f"Restricted to {len(self.cors_origins)} explicit origin(s).")
        elif has_wildcard_cors:
            add_check("cors_policy", "CORS Origin Lockdown", "fail", "Remove '*' from CORS_ORIGINS.")
        else:
            add_check(
                "cors_policy",
                "CORS Origin Lockdown",
                "warning",
                "CORS_ORIGINS currently includes localhost/127.0.0.1; replace with your production frontend domain.",
            )

        if not self.should_enable_api_docs():
            add_check("api_docs", "OpenAPI / Swagger Exposure", "pass", "Public /docs and /redoc are disabled.")
        else:
            add_check(
                "api_docs",
                "OpenAPI / Swagger Exposure",
                "warning",
                "Interactive /docs is currently enabled (automatically disabled when APP_ENV=production).",
            )

        bootstrap_emails = self.get_normalized_bootstrap_emails()
        if bootstrap_emails or not self.allow_first_user_admin:
            add_check(
                "admin_bootstrap",
                "Admin Bootstrap Protection",
                "pass",
                "Initial admin creation is locked to ADMIN_BOOTSTRAP_EMAILS or explicit provisioning.",
            )
        else:
            add_check(
                "admin_bootstrap",
                "Admin Bootstrap Protection",
                "warning",
                "Set ADMIN_BOOTSTRAP_EMAILS so only authorized owner emails can claim initial admin privileges.",
            )

        if self.rate_limit_enabled:
            add_check(
                "rate_limiting",
                "Rate Limiting & Brute-Force Protection",
                "pass",
                "Auth, skill generation, and AI evaluation rate limiters are active.",
            )
        else:
            add_check(
                "rate_limiting",
                "Rate Limiting & Brute-Force Protection",
                "fail",
                "Enable RATE_LIMIT_ENABLED=true in production.",
            )

        ai_ready = bool(self.azure_ai_foundry_endpoint.strip() and self.azure_ai_default_deployment.strip()) and (
            self.azure_ai_auth_mode == "entra_id" or bool(self.azure_ai_foundry_api_key.strip())
        )
        if ai_ready:
            auth_note = (
                "Using Entra ID / Managed Identity (recommended)."
                if self.azure_ai_auth_mode == "entra_id"
                else "Configured via API key (consider AZURE_AI_AUTH_MODE=entra_id for keyless Azure production)."
            )
            add_check("azure_foundry", "Azure AI Foundry Inference", "pass", auth_note)
        else:
            add_check(
                "azure_foundry",
                "Azure AI Foundry Inference",
                "fail",
                "Configure AZURE_AI_FOUNDRY_ENDPOINT, AZURE_AI_DEFAULT_DEPLOYMENT, and credentials.",
            )

        if self.storage_backend == "cosmos":
            cosmos_ok = bool(self.cosmos_endpoint.strip()) and (
                self.cosmos_auth_mode == "entra_id" or bool(self.cosmos_key.strip())
            )
            add_check(
                "storage",
                "Production Persistence Backend",
                "pass" if cosmos_ok else "fail",
                "Azure Cosmos DB configured." if cosmos_ok else "COSMOS_ENDPOINT or credentials missing.",
            )
        else:
            add_check(
                "storage",
                "Production Persistence Backend",
                "warning",
                "Using local SQLite WAL storage (suitable for single-instance persistent volume; switch STORAGE_BACKEND=cosmos for multi-replica scale-out).",
            )

        fail_count = sum(1 for c in checks if c["status"] == "fail")
        warn_count = sum(1 for c in checks if c["status"] == "warning")
        pass_count = sum(1 for c in checks if c["status"] == "pass")
        overall = "action_required" if fail_count > 0 else ("warnings" if warn_count > 0 else "ready")
        score = round(((pass_count + 0.5 * warn_count) / max(1, len(checks))) * 100)

        return {
            "overall_status": overall,
            "readiness_score": score,
            "environment": self.app_env,
            "pass_count": pass_count,
            "warning_count": warn_count,
            "fail_count": fail_count,
            "checks": checks,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
