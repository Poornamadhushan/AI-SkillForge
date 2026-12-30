"""Production security hardening and backend feature tests for AI SkillForge."""

import base64
import io
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch
import zipfile

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.client import AzureFoundryClient, FoundryCompletionResult
from app.core.config import get_settings
from app.core.rate_limit import generation_rate_limiter
from app.core.security import create_oauth_ticket_token
from app.main import create_application
from tests.test_skill_generator import VALID_GENERATED_JSON

PROD_SECRET = "prod-super-strong-random-signing-secret-key-at-least-48-chars!"


def _setup_prod_like_env(tmp_path: Path, monkeypatch, *, app_env: str = "development") -> None:
    generation_rate_limiter.reset()
    monkeypatch.setenv("APP_ENV", app_env)
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "prod_security.db"))
    monkeypatch.setenv("AUTH_SECRET_KEY", PROD_SECRET)
    monkeypatch.setenv("CORS_ORIGINS", '["https://app.skillforge.example"]')
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://app.skillforge.example")
    monkeypatch.setenv("BACKEND_PUBLIC_URL", "https://api.skillforge.example")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "https://example.services.ai.azure.com/models")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "test-placeholder-foundry-key")
    monkeypatch.setenv("AZURE_AI_DEFAULT_DEPLOYMENT", "gpt-4.1-mini")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_AUTH_REQUESTS", "15")
    monkeypatch.setenv("RATE_LIMIT_EVALUATE_REQUESTS", "2")
    monkeypatch.setenv("RATE_LIMIT_DAILY_EVALUATION_CAP_PER_USER", "2")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAILS", "")
    monkeypatch.setenv("ALLOW_FIRST_USER_ADMIN", "true")
    get_settings.cache_clear()


def test_production_guardrails_headers_docs_lockdown_and_probes(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_prod_like_env(tmp_path, monkeypatch, app_env="production")

    # 1. Weak AUTH_SECRET_KEY in production must abort startup
    monkeypatch.setenv("AUTH_SECRET_KEY", "too-short")
    get_settings.cache_clear()
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        with TestClient(create_application()):
            pass

    # 2. Wildcard CORS in production must abort startup
    monkeypatch.setenv("AUTH_SECRET_KEY", PROD_SECRET)
    monkeypatch.setenv("CORS_ORIGINS", '["*"]')
    get_settings.cache_clear()
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        with TestClient(create_application()):
            pass

    # 3. Valid production configuration locks down Swagger, sets HSTS/security headers, and sanitizes /health
    monkeypatch.setenv("CORS_ORIGINS", '["https://app.skillforge.example"]')
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "16384")
    get_settings.cache_clear()
    app = create_application()

    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/api/v1/openapi.json").status_code == 404

        live = client.get("/health/live")
        assert live.status_code == 200
        assert live.json()["data"]["status"] == "alive"
        assert live.headers["x-content-type-options"] == "nosniff"
        assert live.headers["x-frame-options"] == "DENY"
        assert "max-age=" in live.headers["strict-transport-security"]

        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        assert ready.json()["data"]["status"] == "ready"

        # Public /health in production redacts internal db_path and project_name
        pub_health = client.get("/api/v1/health").json()["data"]
        assert "db_path" not in pub_health["storage"]["details"]
        assert pub_health["ai_integration"]["project_name"] == "(redacted)"

        # Auth responses set Cache-Control: no-store
        cfg_res = client.get("/api/v1/auth/config")
        assert "no-store" in cfg_res.headers.get("cache-control", "")

        # Oversized body rejected with 413 PAYLOAD_TOO_LARGE
        oversized = "x" * 20000
        big_res = client.post(
            "/api/v1/auth/login",
            content=oversized,
            headers={"Content-Type": "application/json"},
        )
        assert big_res.status_code == 413
        assert big_res.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_admin_bootstrap_emails_prevents_first_visitor_takeover(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_prod_like_env(tmp_path, monkeypatch, app_env="production")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAILS", "founder@company.com")
    get_settings.cache_clear()

    with TestClient(create_application()) as client:
        # Random first visitor registers BEFORE founder -> gets "user", NOT "admin"!
        visitor = client.post(
            "/api/v1/auth/register",
            json={
                "email": "visitor@external.org",
                "full_name": "First Visitor",
                "password": "StrongPassword123!",
            },
        ).json()["data"]["user"]
        assert visitor["role"] == "user"

        # Authorized founder registers later -> automatically receives "admin"!
        founder = client.post(
            "/api/v1/auth/register",
            json={
                "email": "founder@company.com",
                "full_name": "Platform Founder",
                "password": "StrongPassword123!",
            },
        ).json()["data"]["user"]
        assert founder["role"] == "admin"


def test_oauth_active_providers_deactivates_github_and_linkedin(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_prod_like_env(tmp_path, monkeypatch, app_env="production")
    monkeypatch.setenv("OAUTH_ACTIVE_PROVIDERS", "google")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "gh-id-even-if-set")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "gh-secret-even-if-set")
    get_settings.cache_clear()

    with TestClient(create_application()) as client:
        cfg = client.get("/api/v1/auth/config").json()["data"]
        assert list(cfg["oauth_providers"].keys()) == ["google"]
        assert client.get("/api/v1/auth/oauth/github/authorize").status_code == 403
        assert client.get("/api/v1/auth/oauth/linkedin/authorize").status_code == 403


def test_password_strength_session_revocation_oauth_replay_and_auth_rate_limit(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_prod_like_env(tmp_path, monkeypatch)
    monkeypatch.setenv("RATE_LIMIT_AUTH_REQUESTS", "5")
    get_settings.cache_clear()

    with TestClient(create_application()) as client:
        # Weak password without uppercase/digit rejected with 422
        weak = client.post(
            "/api/v1/auth/register",
            json={
                "email": "user@test.dev",
                "full_name": "Test User",
                "password": "alllowercasepassword",
            },
        )
        assert weak.status_code == 422

        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner@test.dev",
                "full_name": "Owner Admin",
                "password": "InitialPassword123!",
            },
        ).json()["data"]
        token_1 = reg["access_token"]
        user_id = reg["user"]["id"]
        h1 = {"Authorization": f"Bearer {token_1}"}

        # Profile self-service update
        upd = client.patch(
            "/api/v1/auth/me",
            headers=h1,
            json={"full_name": "Updated Owner", "avatar_url": "https://example.com/a.png"},
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["full_name"] == "Updated Owner"

        # Unsafe javascript: avatar URL rejected
        bad_avatar = client.patch(
            "/api/v1/auth/me",
            headers=h1,
            json={"avatar_url": "javascript:alert(1)"},
        )
        assert bad_avatar.status_code == 422

        # Password rotation invalidates old JWT (token_1) and returns fresh valid JWT (token_2)
        pw_res = client.post(
            "/api/v1/auth/change-password",
            headers=h1,
            json={
                "current_password": "InitialPassword123!",
                "new_password": "RotatedPassword456!",
            },
        )
        assert pw_res.status_code == 200
        token_2 = pw_res.json()["data"]["access_token"]
        h2 = {"Authorization": f"Bearer {token_2}"}

        assert client.get("/api/v1/auth/me", headers=h1).status_code == 401
        assert client.get("/api/v1/auth/me", headers=h2).status_code == 200

        # Explicit logout immediately revokes token_2 JTI
        assert client.post("/api/v1/auth/logout", headers=h2).status_code == 200
        assert client.get("/api/v1/auth/me", headers=h2).status_code == 401

        # OAuth exchange ticket is strictly one-time-use (replay blocked)
        settings = get_settings()
        ticket = create_oauth_ticket_token(
            user_id=user_id,
            provider="google",
            settings=settings,
        )
        first_exchange = client.post("/api/v1/auth/oauth/exchange", json={"ticket": ticket})
        assert first_exchange.status_code == 200
        replay_exchange = client.post("/api/v1/auth/oauth/exchange", json={"ticket": ticket})
        assert replay_exchange.status_code == 401
        assert "already been used" in replay_exchange.json()["error"]["message"].lower()

        # Brute-force login attempts hit 429 rate limit
        generation_rate_limiter.reset()
        for _ in range(5):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": "owner@test.dev", "password": "WrongPassword999!"},
            )
            assert r.status_code == 401
        sixth = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@test.dev", "password": "WrongPassword999!"},
        )
        assert sixth.status_code == 429


def test_personal_api_keys_zip_import_duplicate_eval_limits_and_admin_readiness(
    tmp_path: Path, monkeypatch
) -> None:
    _setup_prod_like_env(tmp_path, monkeypatch)

    mocked_gen = FoundryCompletionResult(
        content=json.dumps(VALID_GENERATED_JSON),
        deployment="gpt-4.1-mini",
        prompt_tokens=300,
        completion_tokens=400,
        total_tokens=700,
    )
    mocked_eval = FoundryCompletionResult(
        content=json.dumps(
            {
                "overall_score": 90,
                "clarity_score": 90,
                "determinism_score": 90,
                "safety_score": 95,
                "testability_score": 85,
                "strengths": ["Solid structure"],
                "issues": [],
                "recommendations": [],
            }
        ),
        deployment="gpt-4.1-mini",
        prompt_tokens=150,
        completion_tokens=80,
        total_tokens=230,
    )

    with patch.object(
        AzureFoundryClient,
        "invoke_chat_completion",
        new=AsyncMock(
            side_effect=[mocked_gen, mocked_eval, mocked_eval, mocked_eval]
        ),
    ):
        with TestClient(create_application()) as client:
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "admin@company.dev",
                    "full_name": "Admin Engineer",
                    "password": "StrongPassword123!",
                },
            ).json()["data"]
            jwt_headers = {"Authorization": f"Bearer {reg['access_token']}"}

            # 1. Generate a skill
            gen = client.post(
                "/api/v1/skills/generate",
                headers=jwt_headers,
                json={
                    "name": "FastAPI Security Auditor",
                    "category": "security",
                    "description": "Audit FastAPI routers for OWASP API security flaws.",
                },
            )
            assert gen.status_code == 201
            skill_id = gen.json()["data"]["skill"]["id"]

            # 2. Issue a read-only Personal API Key (skills:read)
            key_res = client.post(
                "/api/v1/auth/api-keys",
                headers=jwt_headers,
                json={"name": "CI Read Key", "scopes": ["skills:read"], "expires_in_days": 30},
            )
            assert key_res.status_code == 201
            key_data = key_res.json()["data"]
            raw_api_key = key_data["api_key"]
            key_id = key_data["id"]
            assert raw_api_key.startswith("skf_")

            api_key_headers = {"X-API-Key": raw_api_key}

            # Read-only API key CAN list and export skills
            assert client.get("/api/v1/skills", headers=api_key_headers).status_code == 200
            zip_res = client.get(
                f"/api/v1/skills/{skill_id}/export", headers=api_key_headers
            )
            assert zip_res.status_code == 200

            # Read-only API key CANNOT mutate skills, generate skills, or access /admin or /auth/api-keys
            assert (
                client.delete(f"/api/v1/skills/{skill_id}", headers=api_key_headers).status_code
                == 403
            )
            assert (
                client.post(
                    "/api/v1/skills/generate",
                    headers=api_key_headers,
                    json={
                        "name": "Blocked Gen",
                        "category": "security",
                        "description": "Should fail scope check.",
                    },
                ).status_code
                == 403
            )
            assert client.get("/api/v1/admin/overview", headers=api_key_headers).status_code == 403
            assert client.get("/api/v1/auth/api-keys", headers=api_key_headers).status_code == 403

            # Revoking API key disables it immediately
            assert (
                client.delete(f"/api/v1/auth/api-keys/{key_id}", headers=jwt_headers).status_code
                == 200
            )
            assert client.get("/api/v1/skills", headers=api_key_headers).status_code == 401

            # 3. Duplicate skill
            dup_res = client.post(
                f"/api/v1/skills/{skill_id}/duplicate",
                headers=jwt_headers,
                json={"name": "FastAPI Security Auditor v2"},
            )
            assert dup_res.status_code == 201
            assert dup_res.json()["data"]["name"] == "FastAPI Security Auditor v2"
            assert dup_res.json()["data"]["status"] == "draft"

            # 4. Safe ZIP Import round-trip from exported archive (base64 JSON)
            b64_zip = base64.b64encode(zip_res.content).decode("ascii")
            imp_res = client.post(
                "/api/v1/skills/import",
                headers=jwt_headers,
                json={
                    "archive_base64": b64_zip,
                    "name": "Imported Auditor Skill",
                    "category": "security",
                },
            )
            assert imp_res.status_code == 201
            imported_skill = imp_res.json()["data"]
            assert imported_skill["name"] == "Imported Auditor Skill"
            assert any(f["path"] == "SKILL.md" for f in imported_skill["files"])

            # Malicious ZIP with path traversal is rejected with 422
            bad_buf = io.BytesIO()
            with zipfile.ZipFile(bad_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("../../etc/passwd", "root:x:0:0")
            bad_imp = client.post(
                "/api/v1/skills/import",
                headers={**jwt_headers, "Content-Type": "application/zip"},
                content=bad_buf.getvalue(),
            )
            assert bad_imp.status_code == 422

            # 5. AI review evaluation rate limit / daily cap (capped at 2 in _setup_prod_like_env)
            assert (
                client.post(
                    f"/api/v1/skills/{skill_id}/evaluate",
                    headers=jwt_headers,
                    json={"include_ai_review": True},
                ).status_code
                == 200
            )
            assert (
                client.post(
                    f"/api/v1/skills/{skill_id}/evaluate",
                    headers=jwt_headers,
                    json={"include_ai_review": True},
                ).status_code
                == 200
            )
            third_ai_eval = client.post(
                f"/api/v1/skills/{skill_id}/evaluate",
                headers=jwt_headers,
                json={"include_ai_review": True},
            )
            assert third_ai_eval.status_code == 429
            # Deterministic structural check remains free & available even after AI review cap!
            free_eval = client.post(
                f"/api/v1/skills/{skill_id}/evaluate",
                headers=jwt_headers,
                json={"include_ai_review": False},
            )
            assert free_eval.status_code == 200

            # 6. Admin Production Readiness & Governance Audit Logs
            readiness = client.get("/api/v1/admin/readiness", headers=jwt_headers)
            assert readiness.status_code == 200
            r_data = readiness.json()["data"]
            assert r_data["storage_connected"] is True
            assert len(r_data["checks"]) >= 8

            audits = client.get("/api/v1/admin/audit-logs", headers=jwt_headers)
            assert audits.status_code == 200
            actions = {row["action"] for row in audits.json()["data"]}
            assert "auth.register" in actions
            assert "auth.api_key.created" in actions
            assert "auth.api_key.revoked" in actions
