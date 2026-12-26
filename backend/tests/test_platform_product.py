"""End-to-end automated tests for real-world User Studio & Admin Panel workflows."""

import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.client import AzureFoundryClient, FoundryCompletionResult
from app.core.config import get_settings
from app.core.exceptions import AIProviderException
from app.core.rate_limit import generation_rate_limiter
from app.main import create_application
from tests.test_skill_generator import VALID_GENERATED_JSON


def _setup_env(tmp_path: Path, monkeypatch) -> None:
    generation_rate_limiter.reset()
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "product_test.db"))
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-only-product-secret-key-123")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "https://example.services.ai.azure.com/models")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "test-placeholder-key")
    monkeypatch.setenv("AZURE_AI_DEFAULT_DEPLOYMENT", "gpt-4o-mini")
    monkeypatch.setenv("RATE_LIMIT_DAILY_GENERATION_CAP_PER_USER", "10")
    monkeypatch.setenv("AI_INPUT_COST_PER_1K_TOKENS_USD", "0.002")
    monkeypatch.setenv("AI_OUTPUT_COST_PER_1K_TOKENS_USD", "0.008")
    get_settings.cache_clear()


def _register(client: TestClient, email: str, name: str) -> tuple[dict, dict]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    data = res.json()["data"]
    return data["user"], {"Authorization": f"Bearer {data['access_token']}"}


def test_user_quota_templates_settings_analytics_moderation_and_logs(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_env(tmp_path, monkeypatch)
    app = create_application()

    with TestClient(app) as client:
        # 1. Public auth config & seeded starter templates
        auth_cfg = client.get("/api/v1/auth/config").json()["data"]
        assert auth_cfg["signups_enabled"] is True
        assert auth_cfg["first_user_setup"] is True

        public_tpls = client.get("/api/v1/templates").json()["data"]
        assert len(public_tpls) == 6
        titles = {t["title"] for t in public_tpls}
        assert "Code Reviewer" in titles
        assert "API Doc Writer" in titles

        # 2. Register Admin (first user) and Standard User
        admin_user, admin_headers = _register(client, "admin@company.com", "Admin Owner")
        std_user, user_headers = _register(client, "user@company.com", "Regular User")
        assert admin_user["role"] == "admin"
        assert std_user["role"] == "user"

        # 3. User checks clean daily quota ("10 of 10 left today")
        quota_before = client.get("/api/v1/workspace/quota", headers=user_headers).json()["data"]
        assert quota_before["daily_limit"] == 10
        assert quota_before["used_today"] == 0
        assert quota_before["remaining"] == 10
        assert quota_before["generation_available"] is True

        # 4. User generates a skill (no separate objective required — single prompt flow!)
        mocked_ok = FoundryCompletionResult(
            content=json.dumps(VALID_GENERATED_JSON),
            deployment="gpt-4o-mini",
            model="gpt-4o-mini",
            prompt_tokens=500,
            completion_tokens=500,
            total_tokens=1000,
            latency_ms=420.0,
        )
        with patch.object(
            AzureFoundryClient,
            "invoke_chat_completion",
            new=AsyncMock(return_value=mocked_ok),
        ):
            gen_res = client.post(
                "/api/v1/skills/generate",
                headers=user_headers,
                json={
                    "name": "PR Code Reviewer",
                    "category": "engineering",
                    "description": "Review pull requests for bugs, security issues, and clarity.",
                },
            )
            assert gen_res.status_code == 201
            skill_id = gen_res.json()["data"]["skill"]["id"]

        # Quota decrements to 9 of 10 left today
        quota_after = client.get("/api/v1/workspace/quota", headers=user_headers).json()["data"]
        assert quota_after["used_today"] == 1
        assert quota_after["remaining"] == 9

        # 5. Simulate a failed generation and confirm failure does NOT consume user's daily quota
        #    AND appears in Admin Generation Logs with error details!
        with patch.object(
            AzureFoundryClient,
            "invoke_chat_completion",
            new=AsyncMock(
                side_effect=AIProviderException(
                    "Upstream model timeout",
                    code="AI_TIMEOUT",
                    status_code=504,
                )
            ),
        ):
            fail_res = client.post(
                "/api/v1/skills/generate",
                headers=user_headers,
                json={
                    "name": "Timeout Skill",
                    "category": "testing",
                    "description": "Should log failure without decrementing daily allowance.",
                },
            )
            assert fail_res.status_code == 504

        quota_post_fail = client.get("/api/v1/workspace/quota", headers=user_headers).json()["data"]
        assert quota_post_fail["remaining"] == 9

        failed_logs = client.get(
            "/api/v1/admin/logs?status=failed", headers=admin_headers
        ).json()["data"]
        assert len(failed_logs) == 1
        assert failed_logs[0]["error_code"] == "AI_TIMEOUT"
        assert failed_logs[0]["user_email"] == "user@company.com"
        assert failed_logs[0]["skill_name"] == "Timeout Skill"

        # 6. Admin sets custom per-user daily limit = 3 for user@company.com
        patch_res = client.patch(
            f"/api/v1/admin/users/{std_user['id']}",
            headers=admin_headers,
            json={"daily_limit": 3},
        )
        assert patch_res.status_code == 200
        custom_quota = client.get("/api/v1/workspace/quota", headers=user_headers).json()["data"]
        assert custom_quota["daily_limit"] == 3
        assert custom_quota["remaining"] == 2

        # 7. Admin updates Platform Settings (disable signups + set announcement)
        settings_res = client.put(
            "/api/v1/admin/settings",
            headers=admin_headers,
            json={
                "signups_enabled": False,
                "default_daily_generation_limit": 15,
                "announcement": "Welcome to AI SkillForge!",
            },
        )
        assert settings_res.status_code == 200
        assert client.get("/api/v1/auth/config").json()["data"]["signups_enabled"] is False

        # New registration is now blocked with 403
        blocked_reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "blocked@company.com",
                "full_name": "Blocked",
                "password": "StrongPassword123!",
            },
        )
        assert blocked_reg.status_code == 403

        # 8. Admin Overview & Analytics reflect users, generations, failures, and tokens
        overview = client.get("/api/v1/admin/overview", headers=admin_headers).json()["data"]
        assert overview["total_users"] == 2
        assert overview["total_skills"] == 1
        assert overview["generations_today"] == 1
        assert overview["failures_today"] == 1
        assert overview["tokens_today"] == 1000

        analytics = client.get(
            "/api/v1/admin/analytics?days=7", headers=admin_headers
        ).json()["data"]
        assert len(analytics["series"]) == 7
        assert analytics["total_generations"] == 1
        assert analytics["total_failures"] == 1
        assert analytics["top_users"][0]["email"] == "user@company.com"

        # 9. Admin creates & hides a starter template
        new_tpl = client.post(
            "/api/v1/admin/templates",
            headers=admin_headers,
            json={
                "title": "Incident Postmortem Writer",
                "category": "devops",
                "summary": "Writes blameless incident postmortems.",
                "description": "Synthesize timeline, root cause, and action items.",
                "is_active": False,
            },
        )
        assert new_tpl.status_code == 201
        tpl_id = new_tpl.json()["data"]["id"]
        # Hidden template not shown to public users, shown to admin
        assert len(client.get("/api/v1/templates").json()["data"]) == 6
        assert len(client.get("/api/v1/admin/templates", headers=admin_headers).json()["data"]) == 7
        assert client.delete(f"/api/v1/admin/templates/{tpl_id}", headers=admin_headers).status_code == 200

        # 10. Admin moderates (views & deletes) user's skill
        mod_list = client.get(
            "/api/v1/admin/skills?search=user@company.com", headers=admin_headers
        ).json()["data"]
        assert len(mod_list) == 1
        assert mod_list[0]["id"] == skill_id
        assert (
            client.delete(f"/api/v1/admin/skills/{skill_id}", headers=admin_headers).status_code
            == 200
        )
        assert len(client.get("/api/v1/skills?scope=mine", headers=user_headers).json()["data"]) == 0
