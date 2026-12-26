"""Factory and dependency provider for the active storage adapter."""

from typing import Optional

from app.core.config import Settings
from app.core.exceptions import ConfigurationException
from app.db.base import StorageAdapter
from app.db.cosmos_adapter import CosmosDBStorageAdapter
from app.db.sqlite_adapter import SQLiteStorageAdapter

_active_adapter: Optional[StorageAdapter] = None


def create_storage_adapter(settings: Settings) -> StorageAdapter:
    """Instantiate the configured storage adapter without altering code call sites."""
    if settings.storage_backend == "sqlite":
        return SQLiteStorageAdapter(db_path=settings.sqlite_db_path)
    if settings.storage_backend == "cosmos":
        return CosmosDBStorageAdapter(
            endpoint=settings.cosmos_endpoint,
            key=settings.cosmos_key,
            database=settings.cosmos_database,
            container=settings.cosmos_container,
        )
    raise ConfigurationException(
        f"Unsupported storage backend: {settings.storage_backend}",
        details={"storage_backend": settings.storage_backend},
    )


def set_storage_adapter(adapter: Optional[StorageAdapter]) -> None:
    """Set the active storage adapter instance (managed by app lifespan)."""
    global _active_adapter
    _active_adapter = adapter


def get_storage_adapter() -> StorageAdapter:
    """FastAPI dependency returning the active storage adapter."""
    if _active_adapter is None:
        raise RuntimeError("Storage adapter has not been initialized.")
    return _active_adapter
