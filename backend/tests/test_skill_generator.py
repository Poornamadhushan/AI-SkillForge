"""Automated tests for Phase 2 + High Priority features (Auth/RBAC, Rate Limiting, Evaluator, Editor).

All AI tests use mocked Azure AI Foundry responses so no paid Azure calls are executed.
"""

import asyncio
import io
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch
import zipfile

from azure.core.exceptions import ClientAuthenticationError, ResourceNotFoundError
from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.client import AzureFoundryClient, FoundryCompletionResult, normalize_foundry_endpoint
from app.ai.config import FoundryConfig
from app.core.config import get_settings
from app.core.exceptions import AIProviderException, AIServiceNotConfiguredException
from app.core.rate_limit import generation_rate_limiter
from app.main import create_application
from app.schemas.skill import SkillFile, validate_safe_package_path


VALID_GENERATED_JSON = {
    "skill_name": "FastAPI Security Auditor",
    "description": "Audits FastAPI routes, dependencies, and auth middleware for security defects.",
    "metadata": {
        "slug": "fastapi-security-auditor",
        "version": "1.0.0",
        "target_environment": "Antigravity",
        "instructions_style": "step_by_step",
        "capabilities": ["static-analysis", "route-inspection"],
        "inputs": ["FastAPI router files"],
        "outputs": ["Prioritized markdown security audit"],
        "constraints": ["Never execute untrusted application code"],
        "security_guardrails": ["Do not log credentials or secret tokens"],
        "tags": ["fastapi", "security", "audit"],
    },
    "files": [
        {
            "path": "SKILL.md",
            "language": "markdown",
            "description": "Primary Agent Skill specification.",
            "content": (
                "---\n"
                "name: fastapi-security-auditor\n"
                "description: Audits FastAPI applications for security gaps.\n"
                "---\n"
                "# FastAPI Security Auditor\n\n"
                "## Purpose\nAudit FastAPI endpoints and middleware.\n\n"
                "## Activation Conditions\nUse when reviewing FastAPI routes.\n\n"
                "## Required Inputs\n- Target router directory\n\n"
                "## Expected Outputs\n- Findings table\n\n"
                "## Instructions\n1. Inspect routes.\n\n"
                "## Workflow\n1. Enumerate endpoints.\n2. Check auth dependencies.\n\n"
                "## Constraints\n- Read-only inspection only.\n\n"
                "## Error Handling\n- Report unreadable files clearly.\n\n"
                "## Safety Guardrails\n- Never print secrets.\n\n"
                "## Verification Criteria\n- Confirm every finding maps to a file and line.\n"
            ),
        },
        {
            "path": "README.md",
            "language": "markdown",
            "description": "Human-readable overview.",
            "content": "# FastAPI Security Auditor\n\nAudit FastAPI applications safely.\n",
        },
        {
            "path": "references/reference.md",
            "language": "markdown",
            "description": "OWASP API checklist reference.",
            "content": "# OWASP API Checklist\n\n- Broken Object Level Authorization\n",
        },
    ],
}


def _configure_test_env(
    tmp_path: Path,
    monkeypatch,
    *,
    configure_foundry: bool = True,
    rate_limit_requests: int = 20,
    daily_cap: int = 50,
) -> None:
    db_file = tmp_path / "phase2_test.db"
    generation_rate_limiter.reset()
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    monkeypatch.setenv("AUTH_SECRET_KEY", "unit-test-only-signing-secret-key")
    monkeypatch.setenv("AI_TOKEN_TRACKING_ENABLED", "true")
    monkeypatch.setenv("AI_INPUT_COST_PER_1K_TOKENS_USD", "0.005")
    monkeypatch.setenv("AI_OUTPUT_COST_PER_1K_TOKENS_USD", "0.015")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_GENERATE_REQUESTS", str(rate_limit_requests))
    monkeypatch.setenv("RATE_LIMIT_GENERATE_WINDOW_SECONDS", "60")
    monkeypatch.setenv("RATE_LIMIT_DAILY_GENERATION_CAP_PER_USER", str(daily_cap))

    if configure_foundry:
        monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "https://example.services.ai.azure.com/models")
        monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "test-only-placeholder-key")
        monkeypatch.setenv("AZURE_AI_DEFAULT_DEPLOYMENT", "gpt-4o-mini")
        monkeypatch.setenv("AZURE_AI_AUTH_MODE", "api_key")
    else:
        monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "")
        monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "")
        monkeypatch.setenv("AZURE_AI_DEFAULT_DEPLOYMENT", "")

    get_settings.cache_clear()


def _register_and_headers(client: TestClient, email: str, name: str = "Test User") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": name,
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    return {
        "user": data["user"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def test_path_traversal_and_package_validation() -> None:
    assert validate_safe_package_path("SKILL.md") == "SKILL.md"
    assert validate_safe_package_path("references\\checklist.md") == "references/checklist.md"

    with pytest.raises(ValueError):
        validate_safe_package_path("../secrets.txt")

    with pytest.raises(ValueError):
        validate_safe_package_path("/etc/passwd")

    with pytest.raises(ValueError):
        SkillFile(path="arbitrary/file.txt", content="bad", language="text")


def test_foundry_config_and_endpoint_normalization() -> None:
    cfg_unconfigured = FoundryConfig()
    assert cfg_unconfigured.is_configured is False

    cfg_entra = FoundryConfig(
        endpoint="https://myres.services.ai.azure.com/models",
        default_deployment="gpt-4o",
        auth_mode="entra_id",
    )
    assert cfg_entra.is_configured is True

    normalized = normalize_foundry_endpoint("https://myres.openai.azure.com/", "gpt-4o-mini")
    assert normalized == "https://myres.openai.azure.com/openai/deployments/gpt-4o-mini"


def test_auth_rbac_and_ownership_isolation(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=False)
    app = create_application()

    with TestClient(app) as client:
        # Unauthenticated requests rejected
        assert client.get("/api/v1/skills").status_code == 401
        assert client.get("/api/v1/admin/users").status_code == 401

        admin = _register_and_headers(client, "admin@example.com", "Admin")
        user_a = _register_and_headers(client, "alice@example.com", "Alice")
        user_b = _register_and_headers(client, "bob@example.com", "Bob")

        assert admin["user"]["role"] == "admin"
        assert user_a["user"]["role"] == "user"
        assert user_b["user"]["role"] == "user"

        # Standard users cannot access admin endpoints
        assert client.get("/api/v1/system/status", headers=user_a["headers"]).status_code == 403
        assert client.get("/api/v1/admin/users", headers=user_a["headers"]).status_code == 403
        assert client.get("/api/v1/ai/usage/logs", headers=user_a["headers"]).status_code == 403

        # Alice creates a skill; Bob cannot read/edit/delete it; Admin can
        create_res = client.post(
            "/api/v1/skills",
            headers=user_a["headers"],
            json={
                "name": "Alice Private Skill",
                "category": "engineering",
                "description": "Owned by Alice only.",
            },
        )
        assert create_res.status_code == 201
        skill_id = create_res.json()["data"]["id"]

        assert client.get(f"/api/v1/skills/{skill_id}", headers=user_b["headers"]).status_code == 403
        assert client.delete(f"/api/v1/skills/{skill_id}", headers=user_b["headers"]).status_code == 403
        assert len(client.get("/api/v1/skills", headers=user_b["headers"]).json()["data"]) == 0
        assert client.get(f"/api/v1/skills/{skill_id}", headers=admin["headers"]).status_code == 200

        # Admin suspends Bob; Bob cannot log in or use token
        suspend_res = client.patch(
            f"/api/v1/admin/users/{user_b['user']['id']}",
            headers=admin["headers"],
            json={"is_active": False},
        )
        assert suspend_res.status_code == 200
        assert suspend_res.json()["data"]["is_active"] is False
        assert client.get("/api/v1/skills", headers=user_b["headers"]).status_code == 401


def test_generate_fails_gracefully_when_azure_unconfigured(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=False)
    app = create_application()

    with TestClient(app) as client:
        auth = _register_and_headers(client, "dev@example.com", "Dev")
        res = client.post(
            "/api/v1/skills/generate",
            headers=auth["headers"],
            json={
                "name": "Test Skill",
                "category": "engineering",
                "objective": "Verify unconfigured Foundry handling",
                "description": "Ensure missing Azure AI Foundry config returns a clear 501 error.",
            },
        )
        assert res.status_code == 501
        body = res.json()
        assert body["success"] is False
        assert body["error"]["code"] == "AI_SERVICE_NOT_CONFIGURED"


def test_generate_request_validation(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=True)
    app = create_application()

    with TestClient(app) as client:
        auth = _register_and_headers(client, "dev@example.com", "Dev")
        res = client.post(
            "/api/v1/skills/generate",
            headers=auth["headers"],
            json={
                "name": "A",
                "category": "x",
                "objective": "short",
                "description": "short",
            },
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"


def test_full_skill_generation_edit_evaluate_export_and_usage(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=True)
    app = create_application()

    mocked_gen = FoundryCompletionResult(
        content=json.dumps(VALID_GENERATED_JSON),
        deployment="gpt-4o-mini",
        model="gpt-4o-mini",
        prompt_tokens=400,
        completion_tokens=600,
        total_tokens=1000,
        finish_reason="stop",
        latency_ms=312.5,
    )
    mocked_eval = FoundryCompletionResult(
        content=json.dumps(
            {
                "overall_score": 92,
                "clarity_score": 94,
                "determinism_score": 90,
                "safety_score": 95,
                "testability_score": 89,
                "strengths": ["Clear YAML frontmatter", "Explicit safety guardrails"],
                "issues": [],
                "recommendations": ["Add a sample report in examples/example.md"],
            }
        ),
        deployment="gpt-4o-mini",
        model="gpt-4o-mini",
        prompt_tokens=200,
        completion_tokens=100,
        total_tokens=300,
    )

    with patch.object(
        AzureFoundryClient,
        "invoke_chat_completion",
        new=AsyncMock(side_effect=[mocked_gen, mocked_eval]),
    ):
        with TestClient(app) as client:
            admin = _register_and_headers(client, "admin@example.com", "Admin")
            headers = admin["headers"]

            # 1. Generate & auto-save
            gen_res = client.post(
                "/api/v1/skills/generate",
                headers=headers,
                json={
                    "name": "FastAPI Security Auditor",
                    "category": "security",
                    "objective": "Audit FastAPI routers and dependencies for security vulnerabilities.",
                    "description": "Perform systematic read-only security audits of FastAPI applications.",
                    "target_environment": "Antigravity",
                    "capabilities": ["static-analysis"],
                    "instructions_style": "step_by_step",
                    "save": True,
                },
            )
            assert gen_res.status_code == 201
            skill = gen_res.json()["data"]["skill"]
            skill_id = skill["id"]
            assert skill["status"] == "generated"
            assert skill["owner_id"] == admin["user"]["id"]

            # 2. Deterministic lint evaluation (no AI call consumed)
            lint_res = client.post(
                f"/api/v1/skills/{skill_id}/evaluate",
                headers=headers,
                json={"include_ai_review": False},
            )
            assert lint_res.status_code == 200
            lint_report = lint_res.json()["data"]
            assert lint_report["overall_status"] == "pass"
            assert lint_report["deterministic_score"] == 100
            assert lint_report["ai_review"] is None

            # 3. AI-assisted rubric evaluation (consumes second mocked response)
            ai_eval_res = client.post(
                f"/api/v1/skills/{skill_id}/evaluate",
                headers=headers,
                json={"include_ai_review": True},
            )
            assert ai_eval_res.status_code == 200
            ai_report = ai_eval_res.json()["data"]
            assert ai_report["ai_review"]["overall_score"] == 92

            # 4. Inline edit via PUT (transitions status to "edited")
            updated_files = list(skill["files"])
            updated_files[1]["content"] = "# FastAPI Security Auditor\n\nUpdated README.\n"
            put_res = client.put(
                f"/api/v1/skills/{skill_id}",
                headers=headers,
                json={"files": updated_files},
            )
            assert put_res.status_code == 200
            assert put_res.json()["data"]["status"] == "edited"

            # 5. Export ZIP and verify edited file content is inside
            zip_res = client.get(f"/api/v1/skills/{skill_id}/export", headers=headers)
            assert zip_res.status_code == 200
            with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
                assert "fastapi-security-auditor/SKILL.md" in zf.namelist()
                readme_bytes = zf.read("fastapi-security-auditor/README.md").decode("utf-8")
                assert "Updated README." in readme_bytes

            # 6. Verify token usage summary + admin logs recorded both generation & evaluation
            usage_res = client.get("/api/v1/ai/usage", headers=headers)
            assert usage_res.status_code == 200
            assert usage_res.json()["data"]["total_requests"] == 2
            assert usage_res.json()["data"]["total_tokens"] == 1300

            logs_res = client.get("/api/v1/ai/usage/logs", headers=headers)
            assert logs_res.status_code == 200
            req_types = {row["request_type"] for row in logs_res.json()["data"]}
            assert req_types == {"skill_generation", "skill_evaluation"}

            # 7. Delete skill & confirm 404
            assert client.delete(f"/api/v1/skills/{skill_id}", headers=headers).status_code == 200
            assert client.get(f"/api/v1/skills/{skill_id}", headers=headers).status_code == 404


def test_rate_limiting_and_daily_cap(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(
        tmp_path,
        monkeypatch,
        configure_foundry=True,
        rate_limit_requests=2,
        daily_cap=2,
    )
    app = create_application()

    mocked_gen = FoundryCompletionResult(
        content=json.dumps(VALID_GENERATED_JSON),
        deployment="gpt-4o-mini",
        prompt_tokens=100,
        completion_tokens=100,
        total_tokens=200,
    )

    with patch.object(
        AzureFoundryClient,
        "invoke_chat_completion",
        new=AsyncMock(return_value=mocked_gen),
    ):
        with TestClient(app) as client:
            auth = _register_and_headers(client, "burst@example.com", "Burst User")
            payload = {
                "name": "Rate Limited Skill",
                "category": "testing",
                "objective": "Verify generation rate limit enforcement",
                "description": "Triggers rate limiter after 2 requests per minute.",
            }
            assert client.post("/api/v1/skills/generate", headers=auth["headers"], json=payload).status_code == 201
            assert client.post("/api/v1/skills/generate", headers=auth["headers"], json=payload).status_code == 201

            third = client.post("/api/v1/skills/generate", headers=auth["headers"], json=payload)
            assert third.status_code == 429
            assert third.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert "retry-after" in third.headers


def test_malformed_and_incomplete_ai_output_rejected(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=True)
    app = create_application()

    malformed = FoundryCompletionResult(
        content="not valid json at all",
        deployment="gpt-4o-mini",
    )
    with patch.object(
        AzureFoundryClient,
        "invoke_chat_completion",
        new=AsyncMock(return_value=malformed),
    ):
        with TestClient(app) as client:
            auth = _register_and_headers(client, "dev@example.com", "Dev")
            res = client.post(
                "/api/v1/skills/generate",
                headers=auth["headers"],
                json={
                    "name": "Broken Output Skill",
                    "category": "testing",
                    "objective": "Verify malformed JSON error handling",
                    "description": "Should return 502 AI_OUTPUT_VALIDATION_ERROR on malformed output.",
                },
            )
            assert res.status_code == 502
            assert res.json()["error"]["code"] == "AI_OUTPUT_VALIDATION_ERROR"


def test_evaluator_detects_security_and_yaml_defects(tmp_path: Path, monkeypatch) -> None:
    _configure_test_env(tmp_path, monkeypatch, configure_foundry=False)
    app = create_application()

    with TestClient(app) as client:
        auth = _register_and_headers(client, "sec@example.com", "Sec Reviewer")
        res = client.post(
            "/api/v1/skills/evaluate",
            headers=auth["headers"],
            json={
                "include_ai_review": False,
                "name": "Flawed Skill",
                "description": "Missing frontmatter and leaks a key.",
                "files": [
                    {
                        "path": "SKILL.md",
                        "language": "markdown",
                        "description": "Broken spec",
                        "content": "# Flawed Skill\napi_key = 'sk_super_secret_123456'\n",
                    }
                ],
            },
        )
        assert res.status_code == 200
        report = res.json()["data"]
        assert report["overall_status"] == "fail"
        failed_ids = {c["check_id"] for c in report["checks"] if not c["passed"]}
        assert "yaml_frontmatter" in failed_ids
        assert "security_scan" in failed_ids


def test_foundry_client_timeout_and_error_handling() -> None:
    config = FoundryConfig(
        endpoint="https://example.services.ai.azure.com/models",
        api_key="fake-key",
        default_deployment="gpt-4o-mini",
        request_timeout_seconds=1.0,
        max_retries=0,
    )
    client = AzureFoundryClient(config)

    unconfigured_client = AzureFoundryClient(FoundryConfig())
    with pytest.raises(AIServiceNotConfiguredException):
        asyncio.run(
            unconfigured_client.invoke_chat_completion(
                system_prompt="sys",
                user_prompt="user",
            )
        )

    mock_sdk_client = MagicMock()
    mock_sdk_client.__aenter__ = AsyncMock(return_value=mock_sdk_client)
    mock_sdk_client.__aexit__ = AsyncMock(return_value=False)
    mock_sdk_client.complete = AsyncMock(side_effect=asyncio.TimeoutError())

    with patch("app.ai.client.ChatCompletionsClient", return_value=mock_sdk_client):
        with pytest.raises(AIProviderException) as exc_info:
            asyncio.run(
                client.invoke_chat_completion(system_prompt="sys", user_prompt="user")
            )
        assert exc_info.value.code == "AI_TIMEOUT"
        assert exc_info.value.status_code == 504

    mock_sdk_client.complete = AsyncMock(side_effect=ClientAuthenticationError("Invalid key"))
    with patch("app.ai.client.ChatCompletionsClient", return_value=mock_sdk_client):
        with pytest.raises(AIProviderException) as exc_info:
            asyncio.run(
                client.invoke_chat_completion(system_prompt="sys", user_prompt="user")
            )
        assert exc_info.value.code == "AI_AUTHENTICATION_FAILED"
        assert exc_info.value.status_code == 401

    mock_sdk_client.complete = AsyncMock(side_effect=ResourceNotFoundError("Not found"))
    with patch("app.ai.client.ChatCompletionsClient", return_value=mock_sdk_client):
        with pytest.raises(AIProviderException) as exc_info:
            asyncio.run(
                client.invoke_chat_completion(system_prompt="sys", user_prompt="user")
            )
        assert exc_info.value.code == "AI_DEPLOYMENT_NOT_FOUND"
        assert exc_info.value.status_code == 404
