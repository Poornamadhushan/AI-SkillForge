"""Database storage abstraction and interchangeable adapter implementations."""

from app.db.base import StorageAdapter, StorageHealth
from app.db.cosmos_adapter import CosmosDBStorageAdapter
from app.db.factory import create_storage_adapter, get_storage_adapter, set_storage_adapter
from app.db.sqlite_adapter import SQLiteStorageAdapter

__all__ = [
    "CosmosDBStorageAdapter",
    "SQLiteStorageAdapter",
    "StorageAdapter",
    "StorageHealth",
    "create_storage_adapter",
    "get_storage_adapter",
    "set_storage_adapter",
]
