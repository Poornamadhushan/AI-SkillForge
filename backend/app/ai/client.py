"""Azure AI Foundry client implementation using azure-ai-inference."""

import asyncio
import time
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from azure.ai.inference.aio import ChatCompletionsClient
from azure.ai.inference.models import SystemMessage, UserMessage
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import (
    ClientAuthenticationError,
    HttpResponseError,
    ResourceNotFoundError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.identity.aio import DefaultAzureCredential
from pydantic import BaseModel, Field

from app.ai.config import FoundryConfig
from app.core.exceptions import AIProviderException, AIServiceNotConfiguredException
from app.core.logging import get_logger

logger = get_logger(__name__)


class FoundryClientStatus(BaseModel):
    """Non-sensitive status snapshot of Azure AI Foundry integration."""

    provider: str = "azure_ai_foundry"
    configured: bool
    live_execution_enabled: bool = False
    auth_mode: str = "api_key"
    project_name: str = ""
    api_version: str = ""
    default_deployment: str = ""
    missing_fields: List[str] = Field(default_factory=list)


class FoundryCompletionResult(BaseModel):
    """Structured result returned from a single chat completion call."""

    content: str
    deployment: str
    model: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    finish_reason: Optional[str] = None
    latency_ms: float = 0.0


@runtime_checkable
class FoundryClientProtocol(Protocol):
    """Protocol defining the contract for Azure AI Foundry client implementations."""

    def get_status(self) -> FoundryClientStatus:
        """Return client configuration and readiness metadata."""
        ...

    async def invoke_chat_completion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        deployment: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> FoundryCompletionResult:
        """Invoke a chat completion on the configured deployment."""
        ...


def normalize_foundry_endpoint(raw_endpoint: str, deployment: str) -> str:
    """Normalize Azure AI Foundry / Azure OpenAI endpoints for ChatCompletionsClient."""
    endpoint = raw_endpoint.strip().rstrip("/")
    lower = endpoint.lower()
    if lower.endswith(".openai.azure.com") and "/openai/deployments/" not in lower:
        return f"{endpoint}/openai/deployments/{deployment}"
    return endpoint


class AzureFoundryClient:
    """Real Azure AI Foundry inference client powered by azure-ai-inference."""

    def __init__(self, config: FoundryConfig) -> None:
        self._config = config

    @property
    def config(self) -> FoundryConfig:
        return self._config

    def _missing_fields(self) -> List[str]:
        missing: List[str] = []
        if not self._config.endpoint.strip():
            missing.append("AZURE_AI_FOUNDRY_ENDPOINT")
        if self._config.auth_mode == "api_key" and not self._config.api_key.strip():
            missing.append("AZURE_AI_FOUNDRY_API_KEY")
        if not self._config.default_deployment.strip():
            missing.append("AZURE_AI_DEFAULT_DEPLOYMENT")
        return missing

    def get_status(self) -> FoundryClientStatus:
        """Return safe configuration diagnostics without exposing credentials."""
        missing = self._missing_fields()
        configured = len(missing) == 0
        return FoundryClientStatus(
            configured=configured,
            live_execution_enabled=configured,
            auth_mode=self._config.auth_mode,
            project_name=self._config.project_name or "(unset)",
            api_version=self._config.api_version,
            default_deployment=self._config.default_deployment or "(unset)",
            missing_fields=missing,
        )

    def _validate_ready(self, deployment: Optional[str]) -> str:
        missing = self._missing_fields()
        if missing:
            raise AIServiceNotConfiguredException(
                "Azure AI Foundry is not configured. Missing required backend environment settings: "
                + ", ".join(missing),
                details={"missing_fields": missing},
            )
        target_deployment = (deployment or self._config.default_deployment).strip()
        if not target_deployment:
            raise AIServiceNotConfiguredException(
                "No Azure AI Foundry model deployment name is configured.",
                details={"missing_fields": ["AZURE_AI_DEFAULT_DEPLOYMENT"]},
            )
        return target_deployment

    async def invoke_chat_completion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        deployment: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> FoundryCompletionResult:
        """Execute a chat completion against the configured Azure AI Foundry deployment."""
        target_deployment = self._validate_ready(deployment)
        endpoint = normalize_foundry_endpoint(self._config.endpoint, target_deployment)
        effective_temp = (
            self._config.temperature if temperature is None else temperature
        )
        effective_max_tokens = (
            self._config.max_completion_tokens if max_tokens is None else max_tokens
        )

        client_kwargs: Dict[str, Any] = {}
        if self._config.api_version.strip():
            client_kwargs["api_version"] = self._config.api_version.strip()

        messages = [
            SystemMessage(content=system_prompt),
            UserMessage(content=user_prompt),
        ]

        last_error: Optional[Exception] = None
        max_attempts = 1 + max(0, self._config.max_retries)

        for attempt in range(1, max_attempts + 1):
            started = time.perf_counter()
            credential = None
            try:
                if self._config.auth_mode == "entra_id":
                    credential = DefaultAzureCredential()
                else:
                    credential = AzureKeyCredential(self._config.api_key.strip())

                async with ChatCompletionsClient(
                    endpoint=endpoint,
                    credential=credential,
                    **client_kwargs,
                ) as client:
                    complete_kwargs: Dict[str, Any] = {
                        "messages": messages,
                        "model": target_deployment,
                        "temperature": effective_temp,
                        "max_tokens": effective_max_tokens,
                    }
                    if response_format in ("json_object", "text"):
                        complete_kwargs["response_format"] = response_format

                    response = await asyncio.wait_for(
                        client.complete(**complete_kwargs),
                        timeout=self._config.request_timeout_seconds,
                    )

                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                choices = getattr(response, "choices", None) or []
                if not choices or not getattr(choices[0], "message", None):
                    raise AIProviderException(
                        "Azure AI Foundry returned an empty choices list.",
                        code="AI_EMPTY_RESPONSE",
                        status_code=502,
                    )

                content = choices[0].message.content or ""
                if not content.strip():
                    raise AIProviderException(
                        "Azure AI Foundry returned an empty message body.",
                        code="AI_EMPTY_RESPONSE",
                        status_code=502,
                    )

                usage = getattr(response, "usage", None)
                prompt_tokens = getattr(usage, "prompt_tokens", None) if usage else None
                completion_tokens = (
                    getattr(usage, "completion_tokens", None) if usage else None
                )
                total_tokens = getattr(usage, "total_tokens", None) if usage else None
                finish_reason = getattr(choices[0], "finish_reason", None)
                model_name = getattr(response, "model", None) or target_deployment

                logger.info(
                    "Azure AI Foundry completion succeeded (deployment=%s, latency_ms=%s, total_tokens=%s)",
                    target_deployment,
                    elapsed_ms,
                    total_tokens,
                )

                return FoundryCompletionResult(
                    content=content,
                    deployment=target_deployment,
                    model=model_name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    finish_reason=str(finish_reason) if finish_reason else None,
                    latency_ms=elapsed_ms,
                )

            except ClientAuthenticationError as exc:
                logger.warning("Azure AI Foundry authentication failed.")
                raise AIProviderException(
                    "Azure AI Foundry authentication failed. Verify your API key or Entra ID permissions.",
                    code="AI_AUTHENTICATION_FAILED",
                    status_code=401,
                    details={"deployment": target_deployment},
                ) from exc

            except ResourceNotFoundError as exc:
                logger.warning("Azure AI Foundry deployment or endpoint not found.")
                raise AIProviderException(
                    f"Configured Azure AI Foundry deployment '{target_deployment}' or endpoint was not found.",
                    code="AI_DEPLOYMENT_NOT_FOUND",
                    status_code=404,
                    details={"deployment": target_deployment},
                ) from exc

            except asyncio.TimeoutError as exc:
                last_error = exc
                logger.warning(
                    "Azure AI Foundry request timed out (attempt %s/%s).",
                    attempt,
                    max_attempts,
                )
                if attempt == max_attempts:
                    raise AIProviderException(
                        f"Azure AI Foundry request timed out after {self._config.request_timeout_seconds}s.",
                        code="AI_TIMEOUT",
                        status_code=504,
                        details={"deployment": target_deployment},
                    ) from exc

            except HttpResponseError as exc:
                status_code = getattr(exc, "status_code", None) or 502
                if status_code in (401, 403):
                    raise AIProviderException(
                        "Azure AI Foundry rejected the credentials for this deployment.",
                        code="AI_AUTHENTICATION_FAILED",
                        status_code=status_code,
                        details={"deployment": target_deployment},
                    ) from exc
                if status_code == 404:
                    raise AIProviderException(
                        f"Deployment '{target_deployment}' was not found at the configured Foundry endpoint.",
                        code="AI_DEPLOYMENT_NOT_FOUND",
                        status_code=404,
                        details={"deployment": target_deployment},
                    ) from exc
                if status_code in (429, 500, 502, 503, 504) and attempt < max_attempts:
                    last_error = exc
                    logger.warning(
                        "Transient Azure AI Foundry error (%s), retrying (%s/%s).",
                        status_code,
                        attempt,
                        max_attempts,
                    )
                else:
                    raise AIProviderException(
                        f"Azure AI Foundry returned HTTP {status_code}: {exc.message}",
                        code="AI_HTTP_ERROR",
                        status_code=502 if status_code >= 500 else status_code,
                        details={"deployment": target_deployment, "upstream_status": status_code},
                    ) from exc

            except (ServiceRequestError, ServiceResponseError) as exc:
                last_error = exc
                logger.warning(
                    "Transient Azure AI Foundry transport error on attempt %s/%s: %s",
                    attempt,
                    max_attempts,
                    exc,
                )
                if attempt == max_attempts:
                    raise AIProviderException(
                        "Unable to reach Azure AI Foundry endpoint. Check network connectivity and endpoint URL.",
                        code="AI_NETWORK_ERROR",
                        status_code=502,
                        details={"deployment": target_deployment},
                    ) from exc
            finally:
                if isinstance(credential, DefaultAzureCredential):
                    await credential.close()

            await asyncio.sleep(min(2.0 * attempt, 4.0))

        raise AIProviderException(
            f"Azure AI Foundry request failed after {max_attempts} attempts: {last_error}",
            code="AI_PROVIDER_ERROR",
            status_code=502,
        )
