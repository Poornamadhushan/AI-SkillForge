"""Shared pytest fixtures isolating unit tests from local developer .env overrides."""

import pytest


@pytest.fixture(autouse=True)
def _isolate_env_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reset optional security and cloud storage env vars so local backend/.env does not pollute tests."""
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAILS", "")
    monkeypatch.setenv("ALLOW_FIRST_USER_ADMIN", "true")
    monkeypatch.setenv("OAUTH_ACTIVE_PROVIDERS", "google,github,linkedin")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("COSMOS_ENDPOINT", "")
    monkeypatch.setenv("COSMOS_KEY", "")
    monkeypatch.setenv("COSMOS_AUTH_MODE", "key")
