"""Azure Cosmos DB adapter interface (ready for future Azure SDK wiring).

This adapter intentionally does NOT provision Azure resources or open network
connections unless explicitly configured and enabled in a later phase.
"""

from typing import Any, Dict, List, Optional

from app.core.exceptions import ConfigurationException, StorageException
from app.core.logging import get_logger
from app.db.base import StorageAdapter, StorageHealth

logger = get_logger(__name__)


class CosmosDBStorageAdapter(StorageAdapter):
    """Azure Cosmos DB implementation of StorageAdapter."""

    backend_name = "cosmos"

    def __init__(
        self,
        endpoint: str,
        key: str,
        database: str,
        container: str,
    ) -> None:
        self._endpoint = endpoint.strip()
        self._key = key.strip()
        self._database = database.strip()
        self._container = container.strip()
        self._connected = False

    def is_configured(self) -> bool:
        """Return True if Cosmos DB endpoint and key are provided."""
        return bool(self._endpoint and self._key and self._database and self._container)

    async def connect(self) -> None:
        if not self.is_configured():
            raise ConfigurationException(
                "Azure Cosmos DB is selected but COSMOS_ENDPOINT / COSMOS_KEY are not configured.",
                details={"backend": self.backend_name},
            )
        logger.info(
            "CosmosDBStorageAdapter initialized in interface mode (database=%s, container=%s).",
            self._database,
            self._container,
        )
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    async def health_check(self) -> StorageHealth:
        return StorageHealth(
            backend=self.backend_name,
            status="configured" if self.is_configured() else "unconfigured",
            connected=self._connected,
            details={
                "database": self._database,
                "container": self._container,
                "note": "Cosmos DB SDK execution is deferred until Azure resources are provisioned.",
            },
        )

    def _not_implemented(self, operation: str) -> StorageException:
        return StorageException(
            f"Cosmos DB operation '{operation}' requires azure-cosmos SDK provisioning in a later phase.",
            details={"backend": self.backend_name, "operation": operation},
        )

    async def put_item(
        self,
        collection: str,
        item_id: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        raise self._not_implemented("put_item")

    async def get_item(
        self,
        collection: str,
        item_id: str,
    ) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_item")

    async def list_items(
        self,
        collection: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_items")

    async def delete_item(self, collection: str, item_id: str) -> bool:
        raise self._not_implemented("delete_item")

    async def save_skill(self, skill_data: Dict[str, Any]) -> Dict[str, Any]:
        raise self._not_implemented("save_skill")

    async def get_skill(self, skill_id: str) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_skill")

    async def list_skills(
        self,
        limit: int = 50,
        offset: int = 0,
        owner_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_skills")

    async def count_skills(self, owner_id: Optional[str] = None) -> int:
        raise self._not_implemented("count_skills")

    async def delete_skill(self, skill_id: str) -> bool:
        raise self._not_implemented("delete_skill")

    async def save_template(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        raise self._not_implemented("save_template")

    async def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_template")

    async def list_templates(self, *, active_only: bool = True) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_templates")

    async def delete_template(self, template_id: str) -> bool:
        raise self._not_implemented("delete_template")

    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        raise self._not_implemented("create_user")

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_user_by_email")

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_user_by_id")

    async def get_user_by_oauth(
        self,
        provider: str,
        provider_user_id: str,
    ) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("get_user_by_oauth")

    async def link_oauth_account(
        self,
        *,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str,
        avatar_url: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("link_oauth_account")

    async def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_users")

    async def update_user(
        self, user_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        raise self._not_implemented("update_user")

    async def count_users(self) -> int:
        raise self._not_implemented("count_users")

    async def record_token_usage(self, record: Dict[str, Any]) -> None:
        raise self._not_implemented("record_token_usage")

    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> Dict[str, Any]:
        raise self._not_implemented("get_token_usage_summary")

    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_token_usage_logs")

    async def list_token_usage_since(self, *, since_iso: str) -> List[Dict[str, Any]]:
        raise self._not_implemented("list_token_usage_since")

    async def count_user_requests_since(
        self,
        *,
        user_id: str,
        since_iso: str,
        request_type: str = "skill_generation",
        only_successful: bool = True,
    ) -> int:
        raise self._not_implemented("count_user_requests_since")
