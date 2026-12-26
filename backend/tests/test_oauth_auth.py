"""Automated tests for Google, GitHub, and LinkedIn OAuth 2.0 / OIDC login flows."""

from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.main import create_application
from app.services.oauth_service import OAuthService


def _base_env(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "oauth_test.db"))
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-only-oauth-secret-key-at-least-32-bytes-long!")
    monkeypatch.setenv("FRONTEND_BASE_URL", "http://127.0.0.1:5173")
    monkeypatch.setenv("BACKEND_PUBLIC_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "")
    monkeypatch.setenv("OAUTH_LINKEDIN_CLIENT_ID", "")
    monkeypatch.setenv("OAUTH_LINKEDIN_CLIENT_SECRET", "")
    get_settings.cache_clear()


def test_oauth_unconfigured_providers_reported_and_rejected_cleanly(
    tmp_path: Path, monkeypatch
) -> None:
    _base_env(tmp_path, monkeypatch)
    app = create_application()

    with TestClient(app) as client:
        cfg = client.get("/api/v1/auth/config").json()["data"]
        providers = cfg["oauth_providers"]
        assert set(providers.keys()) == {"google", "github", "linkedin"}
        assert providers["google"]["enabled"] is False
        assert providers["github"]["enabled"] is False
        assert providers["linkedin"]["enabled"] is False
        assert providers["google"]["callback_url"].endswith(
            "/api/v1/auth/oauth/google/callback"
        )

        res = client.get("/api/v1/auth/oauth/google/authorize")
        assert res.status_code >= 400
        err = res.json()["error"]
        assert "not configured" in err["message"].lower()


def test_google_github_linkedin_oauth_flows_and_account_linking(
    tmp_path: Path, monkeypatch
) -> None:
    _base_env(tmp_path, monkeypatch)
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "google-client-id")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "google-client-secret")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "github-client-id")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "github-client-secret")
    monkeypatch.setenv("OAUTH_LINKEDIN_CLIENT_ID", "linkedin-client-id")
    monkeypatch.setenv("OAUTH_LINKEDIN_CLIENT_SECRET", "linkedin-client-secret")
    get_settings.cache_clear()

    def mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        # Google endpoints
        if url == "https://oauth2.googleapis.com/token":
            return httpx.Response(200, json={"access_token": "g_access_tok"})
        if url == "https://openidconnect.googleapis.com/v1/userinfo":
            return httpx.Response(
                200,
                json={
                    "sub": "google-uid-1001",
                    "email": "founder@skillforge.dev",
                    "email_verified": True,
                    "name": "Founder Admin",
                    "picture": "https://example.com/google-avatar.png",
                },
            )
        # GitHub endpoints (simulating private profile email resolved via /user/emails)
        if url == "https://github.com/login/oauth/access_token":
            return httpx.Response(200, json={"access_token": "gh_access_tok"})
        if url == "https://api.github.com/user":
            return httpx.Response(
                200,
                json={
                    "id": 998877,
                    "login": "devbuilder",
                    "name": "Dev Builder",
                    "email": None,
                    "avatar_url": "https://example.com/gh-avatar.png",
                },
            )
        if url == "https://api.github.com/user/emails":
            return httpx.Response(
                200,
                json=[
                    {"email": "unverified@example.com", "primary": False, "verified": False},
                    {"email": "dev@skillforge.dev", "primary": True, "verified": True},
                ],
            )
        # LinkedIn OIDC endpoints
        if url == "https://www.linkedin.com/oauth/v2/accessToken":
            return httpx.Response(200, json={"access_token": "li_access_tok"})
        if url == "https://api.linkedin.com/v2/userinfo":
            return httpx.Response(
                200,
                json={
                    "sub": "linkedin-uid-2002",
                    "email": "pro@skillforge.dev",
                    "email_verified": True,
                    "given_name": "Elena",
                    "family_name": "Silva",
                    "picture": "https://example.com/li-avatar.png",
                },
            )
        return httpx.Response(404, json={"error": f"Unhandled URL {url}"})

    orig_init = OAuthService.__init__

    def patched_init(self, settings, http_transport=None):
        orig_init(self, settings, http_transport=httpx.MockTransport(mock_handler))

    monkeypatch.setattr(OAuthService, "__init__", patched_init)

    app = create_application()
    with TestClient(app) as client:
        cfg = client.get("/api/v1/auth/config").json()["data"]
        assert cfg["oauth_providers"]["google"]["enabled"] is True
        assert cfg["oauth_providers"]["github"]["enabled"] is True
        assert cfg["oauth_providers"]["linkedin"]["enabled"] is True

        # 1. First user signs in via Google -> becomes platform Admin
        g_start = client.get("/api/v1/auth/oauth/google/authorize").json()["data"]
        assert g_start["authorization_url"].startswith(
            "https://accounts.google.com/o/oauth2/v2/auth?"
        )
        g_state = parse_qs(urlparse(g_start["authorization_url"]).query)["state"][0]

        g_cb = client.get(
            "/api/v1/auth/oauth/google/callback",
            params={"code": "google_auth_code", "state": g_state},
            follow_redirects=False,
        )
        assert g_cb.status_code == 302
        g_redirect_qs = parse_qs(urlparse(g_cb.headers["location"]).query)
        assert g_redirect_qs["provider"] == ["google"]
        g_ticket = g_redirect_qs["oauth_ticket"][0]

        g_session = client.post(
            "/api/v1/auth/oauth/exchange",
            json={"ticket": g_ticket},
        )
        assert g_session.status_code == 200
        g_user = g_session.json()["data"]["user"]
        assert g_user["email"] == "founder@skillforge.dev"
        assert g_user["role"] == "admin"
        assert g_user["avatar_url"] == "https://example.com/google-avatar.png"
        assert g_user["auth_providers"] == ["google"]

        # OAuth-only user attempting password login gets clear provider hint
        pw_attempt = client.post(
            "/api/v1/auth/login",
            json={"email": "founder@skillforge.dev", "password": "SomePassword123!"},
        )
        assert pw_attempt.status_code == 401
        assert "Google" in pw_attempt.json()["error"]["message"]

        # 2. Existing Email user signs in with GitHub -> seamless account linking
        email_reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "dev@skillforge.dev",
                "full_name": "Dev Builder",
                "password": "StrongPassword123!",
            },
        ).json()["data"]["user"]
        assert email_reg["role"] == "user"
        assert email_reg["auth_providers"] == ["email"]

        gh_start = client.get("/api/v1/auth/oauth/github/authorize").json()["data"]
        gh_state = parse_qs(urlparse(gh_start["authorization_url"]).query)["state"][0]
        gh_cb = client.get(
            "/api/v1/auth/oauth/github/callback",
            params={"code": "gh_code", "state": gh_state},
            follow_redirects=False,
        )
        gh_ticket = parse_qs(urlparse(gh_cb.headers["location"]).query)["oauth_ticket"][0]
        gh_user = client.post(
            "/api/v1/auth/oauth/exchange",
            json={"ticket": gh_ticket},
        ).json()["data"]["user"]

        assert gh_user["id"] == email_reg["id"]
        assert gh_user["auth_providers"] == ["email", "github"]
        assert gh_user["avatar_url"] == "https://example.com/gh-avatar.png"

        # 3. Third user signs in with LinkedIn OIDC
        li_start = client.get("/api/v1/auth/oauth/linkedin/authorize").json()["data"]
        li_state = parse_qs(urlparse(li_start["authorization_url"]).query)["state"][0]
        li_cb = client.get(
            "/api/v1/auth/oauth/linkedin/callback",
            params={"code": "li_code", "state": li_state},
            follow_redirects=False,
        )
        li_ticket = parse_qs(urlparse(li_cb.headers["location"]).query)["oauth_ticket"][0]
        li_token_data = client.post(
            "/api/v1/auth/oauth/exchange",
            json={"ticket": li_ticket},
        ).json()["data"]
        assert li_token_data["user"]["email"] == "pro@skillforge.dev"
        assert li_token_data["user"]["full_name"] == "Elena Silva"
        assert li_token_data["user"]["auth_providers"] == ["linkedin"]

        me_res = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {li_token_data['access_token']}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["data"]["auth_providers"] == ["linkedin"]

        # 4. Cross-provider CSRF state mismatch is rejected
        mismatch_cb = client.get(
            "/api/v1/auth/oauth/github/callback",
            params={"code": "gh_code", "state": g_state},
            follow_redirects=False,
        )
        assert mismatch_cb.status_code == 302
        mismatch_qs = parse_qs(urlparse(mismatch_cb.headers["location"]).query)
        assert "oauth_error" in mismatch_qs
        assert "state mismatch" in mismatch_qs["oauth_error"][0].lower()
