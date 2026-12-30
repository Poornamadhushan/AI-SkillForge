"""Centralized domain exceptions and FastAPI error handlers."""

from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger, request_id_ctx

logger = get_logger(__name__)


class AppException(Exception):
    """Base application exception carrying HTTP status and structured error metadata."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "APPLICATION_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class NotFoundException(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class ValidationException(AppException):
    """Raised on domain validation errors."""

    def __init__(self, message: str = "Validation failed", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class AuthenticationException(AppException):
    """Raised when credentials or bearer tokens are invalid or missing."""

    def __init__(
        self,
        message: str = "Authentication required.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="AUTHENTICATION_ERROR",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenException(AppException):
    """Raised when an authenticated user lacks permissions for a resource or role."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class ConflictException(AppException):
    """Raised on duplicate resource creation conflicts."""

    def __init__(
        self,
        message: str = "Resource already exists.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class RateLimitException(AppException):
    """Raised when a user or client exceeds rate or daily generation limits."""

    def __init__(
        self,
        message: str = "Rate limit exceeded. Please wait before retrying.",
        *,
        retry_after_seconds: int = 60,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        merged_details = {"retry_after_seconds": retry_after_seconds, **(details or {})}
        super().__init__(
            message,
            code="RATE_LIMIT_EXCEEDED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=merged_details,
        )


class PayloadTooLargeException(AppException):
    """Raised when a client sends an HTTP body exceeding MAX_REQUEST_BODY_BYTES."""

    def __init__(
        self,
        message: str = "Request payload exceeds the maximum allowed size.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="PAYLOAD_TOO_LARGE",
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            details=details,
        )


class ConfigurationException(AppException):
    """Raised when required environment or service configuration is invalid or missing."""

    def __init__(self, message: str = "Invalid configuration", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="CONFIGURATION_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


class StorageException(AppException):
    """Raised when a storage adapter operation fails."""

    def __init__(self, message: str = "Storage operation failed", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="STORAGE_ERROR",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class AIServiceNotConfiguredException(AppException):
    """Raised when an AI operation is invoked before Azure AI Foundry is configured."""

    def __init__(
        self,
        message: str = "Azure AI Foundry is not configured. Set the required environment variables to enable AI generation.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="AI_SERVICE_NOT_CONFIGURED",
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            details=details,
        )


class AIProviderException(AppException):
    """Raised when Azure AI Foundry rejects, times out, or fails during inference."""

    def __init__(
        self,
        message: str = "Azure AI Foundry request failed.",
        *,
        code: str = "AI_PROVIDER_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
            details=details,
        )


class AIOutputValidationException(AppException):
    """Raised when the AI model response fails structured schema or skill-package validation."""

    def __init__(
        self,
        message: str = "Generated AI output failed structured skill validation.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message,
            code="AI_OUTPUT_VALIDATION_ERROR",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


def _error_payload(
    code: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id_ctx.get("-"),
        },
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers to the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        logger.warning("Application exception [%s]: %s", exc.code, exc.message)
        headers = {}
        if isinstance(exc, RateLimitException) and "retry_after_seconds" in exc.details:
            headers["Retry-After"] = str(exc.details["retry_after_seconds"])
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(_error_payload(exc.code, exc.message, exc.details)),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        safe_errors = jsonable_encoder(exc.errors())
        logger.warning("Request validation error: %s", safe_errors)
        first_msg = "One or more request parameters failed validation."
        if safe_errors and isinstance(safe_errors[0], dict) and safe_errors[0].get("msg"):
            raw_msg = str(safe_errors[0]["msg"])
            first_msg = raw_msg.removeprefix("Value error, ").strip() or first_msg
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                "REQUEST_VALIDATION_ERROR",
                first_msg,
                {"errors": safe_errors},
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                f"HTTP_{exc.status_code}",
                str(exc.detail),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal error occurred.",
            ),
        )
