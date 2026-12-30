"""Factory and dependency provider for the active storage adapter."""

import asyncio
from typing import Optional

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationException
from app.db.base import StorageAdapter
from app.db.cosmos_adapter import CosmosDBStorageAdapter
from app.db.sqlite_adapter import SQLiteStorageAdapter

_active_adapter: Optional[StorageAdapter] = None
_init_lock = asyncio.Lock()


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
            auth_mode=settings.cosmos_auth_mode,
        )
    raise ConfigurationException(
        f"Unsupported storage backend: {settings.storage_backend}",
        details={"storage_backend": settings.storage_backend},
    )


def set_storage_adapter(adapter: Optional[StorageAdapter]) -> None:
    """Set the active storage adapter instance (managed by app lifespan)."""
    global _active_adapter
    _active_adapter = adapter


async def get_storage_adapter() -> StorageAdapter:
    """FastAPI dependency returning the active storage adapter (lazy-initializing in serverless environments)."""
    global _active_adapter
    if _active_adapter is not None:
        return _active_adapter
    async with _init_lock:
        if _active_adapter is None:
            active_settings = get_settings()
            active_settings.validate_production_guardrails()
            adapter = create_storage_adapter(active_settings)
            await adapter.connect()
            _active_adapter = adapter
    return _active_adapter
