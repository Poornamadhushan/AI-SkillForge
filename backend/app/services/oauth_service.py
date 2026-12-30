"""OAuth 2.0 / OpenID Connect client for Google, GitHub, and LinkedIn login."""

from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationException,
    ConfigurationException,
    ForbiddenException,
)
from app.core.logging import get_logger
from app.core.security import create_oauth_state_token, decode_oauth_state_token
from app.schemas.auth import OAuthProvider, OAuthProviderStatus

logger = get_logger(__name__)

PROVIDER_LABELS: Dict[OAuthProvider, str] = {
    "google": "Google",
    "github": "GitHub",
    "linkedin": "LinkedIn",
}


@dataclass(frozen=True)
class OAuthUserProfile:
    """Normalized identity profile returned after an OAuth 2.0 / OIDC handshake."""

    provider: OAuthProvider
    provider_user_id: str
    email: str
    full_name: str
    avatar_url: Optional[str] = None


class OAuthService:
    """Handles authorization URL generation and code-for-profile exchange."""

    def __init__(
        self,
        settings: Settings,
        http_transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._settings = settings
        self._transport = http_transport

    def get_callback_url(self, provider: OAuthProvider) -> str:
        base = self._settings.backend_public_url.rstrip("/")
        prefix = self._settings.api_v1_prefix.rstrip("/")
        return f"{base}{prefix}/auth/oauth/{provider}/callback"

    def _get_credentials(self, provider: OAuthProvider) -> Tuple[str, str]:
        if provider == "google":
            return (
                self._settings.oauth_google_client_id.strip(),
                self._settings.oauth_google_client_secret.strip(),
            )
        if provider == "github":
            return (
                self._settings.oauth_github_client_id.strip(),
                self._settings.oauth_github_client_secret.strip(),
            )
        if provider == "linkedin":
            return (
                self._settings.oauth_linkedin_client_id.strip(),
                self._settings.oauth_linkedin_client_secret.strip(),
            )
        raise ConfigurationException(f"Unsupported OAuth provider '{provider}'.")

    def get_active_providers(self) -> Tuple[OAuthProvider, ...]:
        """Return only OAuth providers activated in OAUTH_ACTIVE_PROVIDERS."""
        all_supported: Tuple[OAuthProvider, ...] = ("google", "github", "linkedin")
        configured_active = {
            p.strip().lower() for p in self._settings.oauth_active_providers if p.strip()
        }
        return tuple(p for p in all_supported if p in configured_active)

    def _assert_provider_active(self, provider: OAuthProvider) -> None:
        if provider not in self.get_active_providers():
            label = PROVIDER_LABELS.get(provider, provider.title())
            raise ForbiddenException(
                f"{label} sign-in is currently deactivated by the administrator."
            )

    def is_provider_enabled(self, provider: OAuthProvider) -> bool:
        if provider not in self.get_active_providers():
            return False
        client_id, client_secret = self._get_credentials(provider)
        return bool(client_id and client_secret)

    def get_provider_statuses(self) -> Dict[OAuthProvider, OAuthProviderStatus]:
        providers = self.get_active_providers()
        return {
            p: OAuthProviderStatus(
                provider=p,
                label=PROVIDER_LABELS[p],
                enabled=self.is_provider_enabled(p),
                callback_url=self.get_callback_url(p),
            )
            for p in providers
        }

    def _require_credentials(self, provider: OAuthProvider) -> Tuple[str, str]:
        self._assert_provider_active(provider)
        client_id, client_secret = self._get_credentials(provider)
        if not client_id or not client_secret:
            label = PROVIDER_LABELS[provider]
            env_prefix = f"OAUTH_{provider.upper()}"
            callback_url = self.get_callback_url(provider)
            raise ConfigurationException(
                f"{label} sign-in is not configured yet. Add {env_prefix}_CLIENT_ID and "
                f"{env_prefix}_CLIENT_SECRET to backend/.env (Callback URL: {callback_url}).",
                details={
                    "provider": provider,
                    "label": label,
                    "callback_url": callback_url,
                    "required_env": [
                        f"{env_prefix}_CLIENT_ID",
                        f"{env_prefix}_CLIENT_SECRET",
                    ],
                },
            )
        return client_id, client_secret

    def build_authorization_url(self, provider: OAuthProvider) -> str:
        """Build a signed OAuth 2.0 authorization redirect URL for the selected provider."""
        client_id, _ = self._require_credentials(provider)
        redirect_uri = self.get_callback_url(provider)
        state = create_oauth_state_token(provider=provider, settings=self._settings)

        if provider == "google":
            params = {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
                "prompt": "select_account",
            }
            return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"

        if provider == "github":
            params = {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "read:user user:email",
                "state": state,
            }
            return f"https://github.com/login/oauth/authorize?{urlencode(params)}"

        if provider == "linkedin":
            params = {
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "openid profile email",
                "state": state,
            }
            return f"https://www.linkedin.com/oauth/v2/authorization?{urlencode(params)}"

        raise ConfigurationException(f"Unsupported OAuth provider '{provider}'.")

    async def exchange_code_for_profile(
        self,
        *,
        provider: OAuthProvider,
        code: str,
        state: str,
    ) -> OAuthUserProfile:
        """Verify CSRF state, exchange authorization code, and fetch verified user profile."""
        decode_oauth_state_token(
            state_token=state,
            expected_provider=provider,
            settings=self._settings,
        )
        client_id, client_secret = self._require_credentials(provider)
        redirect_uri = self.get_callback_url(provider)

        async with httpx.AsyncClient(
            timeout=15.0,
            transport=self._transport,
        ) as client:
            if provider == "google":
                return await self._exchange_google(
                    client, client_id, client_secret, code, redirect_uri
                )
            if provider == "github":
                return await self._exchange_github(
                    client, client_id, client_secret, code, redirect_uri
                )
            if provider == "linkedin":
                return await self._exchange_linkedin(
                    client, client_id, client_secret, code, redirect_uri
                )

        raise ConfigurationException(f"Unsupported OAuth provider '{provider}'.")

    async def _exchange_google(
        self,
        client: httpx.AsyncClient,
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
    ) -> OAuthUserProfile:
        token_res = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            headers={"Accept": "application/json"},
        )
        if token_res.status_code >= 400:
            logger.warning("Google OAuth token exchange failed: %s", token_res.status_code)
            raise AuthenticationException("Google sign-in token exchange failed.")

        access_token = token_res.json().get("access_token")
        if not access_token:
            raise AuthenticationException("Google did not return an access token.")

        userinfo_res = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_res.status_code >= 400:
            raise AuthenticationException("Could not retrieve Google profile details.")

        info = userinfo_res.json()
        sub = str(info.get("sub") or "").strip()
        email = str(info.get("email") or "").strip().lower()
        if not sub or not email:
            raise AuthenticationException(
                "Google account did not supply a valid email address."
            )
        if info.get("email_verified") is False:
            raise AuthenticationException(
                "Your Google email address must be verified before signing in."
            )

        full_name = str(info.get("name") or email.split("@", 1)[0]).strip()
        avatar_url = str(info.get("picture") or "").strip() or None
        return OAuthUserProfile(
            provider="google",
            provider_user_id=sub,
            email=email,
            full_name=full_name,
            avatar_url=avatar_url,
        )

    async def _exchange_github(
        self,
        client: httpx.AsyncClient,
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
    ) -> OAuthUserProfile:
        token_res = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
        if token_res.status_code >= 400:
            logger.warning("GitHub OAuth token exchange failed: %s", token_res.status_code)
            raise AuthenticationException("GitHub sign-in token exchange failed.")

        access_token = token_res.json().get("access_token")
        if not access_token:
            raise AuthenticationException("GitHub did not return an access token.")

        gh_headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        user_res = await client.get("https://api.github.com/user", headers=gh_headers)
        if user_res.status_code >= 400:
            raise AuthenticationException("Could not retrieve GitHub user profile.")

        user_info = user_res.json()
        gh_id = str(user_info.get("id") or "").strip()
        if not gh_id:
            raise AuthenticationException("Invalid GitHub account identifier.")

        # Always check /user/emails to obtain a verified primary email even when private
        emails_res = await client.get(
            "https://api.github.com/user/emails",
            headers=gh_headers,
        )
        verified_email = ""
        if emails_res.status_code < 400 and isinstance(emails_res.json(), list):
            email_rows = emails_res.json()
            primary_verified = next(
                (
                    r.get("email")
                    for r in email_rows
                    if r.get("primary") and r.get("verified") and r.get("email")
                ),
                None,
            )
            any_verified = next(
                (
                    r.get("email")
                    for r in email_rows
                    if r.get("verified") and r.get("email")
                ),
                None,
            )
            verified_email = str(primary_verified or any_verified or "").strip().lower()

        if not verified_email:
            fallback_email = str(user_info.get("email") or "").strip().lower()
            verified_email = fallback_email

        if not verified_email:
            raise AuthenticationException(
                "No verified email address was found on your GitHub account."
            )

        login_handle = str(user_info.get("login") or "").strip()
        full_name = str(
            user_info.get("name") or login_handle or verified_email.split("@", 1)[0]
        ).strip()
        avatar_url = str(user_info.get("avatar_url") or "").strip() or None

        return OAuthUserProfile(
            provider="github",
            provider_user_id=gh_id,
            email=verified_email,
            full_name=full_name,
            avatar_url=avatar_url,
        )

    async def _exchange_linkedin(
        self,
        client: httpx.AsyncClient,
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
    ) -> OAuthUserProfile:
        token_res = await client.post(
            "https://www.linkedin.com/oauth/v2/accessToken",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if token_res.status_code >= 400:
            logger.warning("LinkedIn OAuth token exchange failed: %s", token_res.status_code)
            raise AuthenticationException("LinkedIn sign-in token exchange failed.")

        access_token = token_res.json().get("access_token")
        if not access_token:
            raise AuthenticationException("LinkedIn did not return an access token.")

        userinfo_res = await client.get(
            "https://api.linkedin.com/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_res.status_code >= 400:
            raise AuthenticationException("Could not retrieve LinkedIn profile details.")

        info = userinfo_res.json()
        sub = str(info.get("sub") or "").strip()
        email = str(info.get("email") or "").strip().lower()
        if not sub or not email:
            raise AuthenticationException(
                "LinkedIn account did not provide a valid email address."
            )
        if info.get("email_verified") is False:
            raise AuthenticationException(
                "Your LinkedIn email address must be verified before signing in."
            )

        composed_name = (
            f"{info.get('given_name', '')} {info.get('family_name', '')}".strip()
        )
        full_name = str(
            info.get("name") or composed_name or email.split("@", 1)[0]
        ).strip()
        avatar_url = str(info.get("picture") or "").strip() or None

        return OAuthUserProfile(
            provider="linkedin",
            provider_user_id=sub,
            email=email,
            full_name=full_name,
            avatar_url=avatar_url,
        )
