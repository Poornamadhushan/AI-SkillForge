"""Abstract storage adapter interface for interchangeable persistence backends."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class StorageHealth(BaseModel):
    """Health report returned by a storage adapter."""

    backend: str
    status: str
    connected: bool
    details: Dict[str, Any] = Field(default_factory=dict)


class StorageAdapter(ABC):
    """Interchangeable persistence interface for SQLite and Azure Cosmos DB."""

    backend_name: str = "base"

    @abstractmethod
    async def connect(self) -> None:
        """Initialize connections, schemas, or containers."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Gracefully close connections."""

    @abstractmethod
    async def health_check(self) -> StorageHealth:
        """Verify persistence connectivity and report status."""

    @abstractmethod
    async def put_item(
        self,
        collection: str,
        item_id: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Insert or update a generic document/item by collection and ID."""

    @abstractmethod
    async def get_item(
        self,
        collection: str,
        item_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve a single generic item by collection and ID, or None if missing."""

    @abstractmethod
    async def list_items(
        self,
        collection: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List generic items belonging to a collection."""

    @abstractmethod
    async def delete_item(self, collection: str, item_id: str) -> bool:
        """Delete a generic item by collection and ID. Returns True if deleted."""

    # --- Skills ---
    @abstractmethod
    async def save_skill(self, skill_data: Dict[str, Any]) -> Dict[str, Any]:
        """Persist or update a complete skill package record."""

    @abstractmethod
    async def get_skill(self, skill_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a complete skill package record by ID."""

    @abstractmethod
    async def list_skills(
        self,
        limit: int = 50,
        offset: int = 0,
        owner_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List saved skill package records ordered by newest updated."""

    @abstractmethod
    async def count_skills(self, owner_id: Optional[str] = None) -> int:
        """Return count of saved skills (globally or for a specific owner)."""

    @abstractmethod
    async def delete_skill(self, skill_id: str) -> bool:
        """Delete a saved skill package record by ID."""

    # --- Starter Templates ---
    @abstractmethod
    async def save_template(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create or update a starter skill template."""

    @abstractmethod
    async def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a starter template by ID."""

    @abstractmethod
    async def list_templates(self, *, active_only: bool = True) -> List[Dict[str, Any]]:
        """List starter templates ordered by sort_order and title."""

    @abstractmethod
    async def delete_template(self, template_id: str) -> bool:
        """Delete a starter template by ID."""

    # --- Users & Auth ---
    @abstractmethod
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Persist a new user record."""

    @abstractmethod
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user record by normalized email."""

    @abstractmethod
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user record by ID."""

    @abstractmethod
    async def get_user_by_oauth(
        self,
        provider: str,
        provider_user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve a user linked to a specific OAuth provider identity."""

    @abstractmethod
    async def link_oauth_account(
        self,
        *,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str,
        avatar_url: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Link an OAuth provider identity to an existing user record."""

    @abstractmethod
    async def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all registered users ordered by creation date."""

    @abstractmethod
    async def update_user(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update fields (role, is_active, daily_limit, password_hash, token_version, etc.) on a user."""

    @abstractmethod
    async def count_users(self) -> int:
        """Return total number of registered users."""

    # --- Token Replay & Session Revocation ---
    @abstractmethod
    async def consume_token_jti(
        self,
        *,
        jti: str,
        purpose: str,
        expires_at: str,
        user_id: Optional[str] = None,
    ) -> bool:
        """Atomically record a token JTI as consumed/revoked. Returns True on first insert, False if already present."""

    @abstractmethod
    async def is_token_jti_consumed(
        self,
        jti: str,
        *,
        purpose: Optional[str] = None,
    ) -> bool:
        """Return True if a token JTI has been consumed or revoked."""

    # --- Personal API Keys ---
    @abstractmethod
    async def create_api_key(self, key_data: Dict[str, Any]) -> Dict[str, Any]:
        """Persist a hashed personal API key record."""

    @abstractmethod
    async def get_api_key_by_hash(self, key_hash: str) -> Optional[Dict[str, Any]]:
        """Look up an API key record by SHA-256 key hash."""

    @abstractmethod
    async def list_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        """List API key metadata belonging to a user (never returns raw key or hash)."""

    @abstractmethod
    async def revoke_api_key(self, key_id: str, user_id: str) -> bool:
        """Deactivate or remove a personal API key owned by user_id."""

    @abstractmethod
    async def touch_api_key_usage(self, key_id: str) -> None:
        """Update last_used_at timestamp on an API key."""

    # --- Security & Governance Audit Logs ---
    @abstractmethod
    async def record_audit_log(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Append an immutable security or admin governance audit event."""

    @abstractmethod
    async def list_audit_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        action: Optional[str] = None,
        actor_user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query recent security and administrative audit events."""

    # --- Token Usage, Analytics & Logs ---
    @abstractmethod
    async def record_token_usage(self, record: Dict[str, Any]) -> None:
        """Persist an AI generation/evaluation usage and status log record."""

    @abstractmethod
    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Return aggregated token usage totals across recorded entries."""

    @abstractmethod
    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List recent AI generation/evaluation log rows."""

    @abstractmethod
    async def list_token_usage_since(self, *, since_iso: str) -> List[Dict[str, Any]]:
        """Return all usage rows since a given ISO UTC timestamp for analytics."""

    @abstractmethod
    async def count_user_requests_since(
        self,
        *,
        user_id: str,
        since_iso: str,
        request_type: str = "skill_generation",
        only_successful: bool = True,
    ) -> int:
        """Count AI requests recorded for a user since a given ISO UTC timestamp."""
