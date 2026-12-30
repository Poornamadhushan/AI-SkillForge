"""Azure Cosmos DB async production implementation of StorageAdapter.

Uses single-container logical partitioning (`collection` partition key) via
`azure.cosmos.aio.CosmosClient`, supporting both Account Key and Entra ID
(`DefaultAzureCredential`) authentication. Does NOT auto-create paid Azure
resources; connects to an existing provisioned database and container.
"""

from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

from azure.identity.aio import DefaultAzureCredential

from app.core.exceptions import ConfigurationException, ConflictException, StorageException
from app.core.logging import get_logger
from app.db.base import StorageAdapter, StorageHealth
from app.db.seed_templates import DEFAULT_STARTER_TEMPLATES
from app.schemas.skill import slugify_skill_name

logger = get_logger(__name__)

_SYSTEM_FIELDS = {"_rid", "_self", "_etag", "_attachments", "_ts", "collection", "doc_id"}


def _clean_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    cleaned = {k: v for k, v in doc.items() if k not in _SYSTEM_FIELDS}
    if "entity_id" in cleaned:
        cleaned["id"] = cleaned.pop("entity_id")
    return cleaned


class CosmosDBStorageAdapter(StorageAdapter):
    """Production Azure Cosmos DB NoSQL implementation of StorageAdapter."""

    backend_name = "cosmos"

    def __init__(
        self,
        endpoint: str,
        key: str,
        database: str,
        container: str,
        auth_mode: Literal["key", "entra_id"] = "key",
    ) -> None:
        self._endpoint = endpoint.strip()
        self._key = key.strip()
        self._database_name = database.strip()
        self._container_name = container.strip()
        self._auth_mode = auth_mode
        self._client: Any = None
        self._credential: Any = None
        self._container_client: Any = None
        self._connected = False

    def is_configured(self) -> bool:
        """Return True if Cosmos DB endpoint, database, container, and auth are configured."""
        has_target = bool(self._endpoint and self._database_name and self._container_name)
        if self._auth_mode == "entra_id":
            return has_target
        return has_target and bool(self._key)

    async def connect(self) -> None:
        if not self.is_configured():
            raise ConfigurationException(
                "Azure Cosmos DB is selected but COSMOS_ENDPOINT or credentials are not configured.",
                details={"backend": self.backend_name, "auth_mode": self._auth_mode},
            )
        try:
            from azure.cosmos.aio import CosmosClient  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ConfigurationException(
                "azure-cosmos package is required when STORAGE_BACKEND=cosmos. Install it with 'pip install azure-cosmos'.",
                details={"backend": self.backend_name},
            ) from exc

        try:
            if self._auth_mode == "entra_id":
                self._credential = DefaultAzureCredential()
                credential: Any = self._credential
            else:
                credential = self._key

            self._client = CosmosClient(url=self._endpoint, credential=credential)
            db_client = self._client.get_database_client(self._database_name)
            self._container_client = db_client.get_container_client(self._container_name)
            # Verify connectivity against provisioned container
            await self._container_client.read()
            self._connected = True
            await self._seed_templates_if_needed()
            logger.info(
                "Connected to Azure Cosmos DB (database=%s, container=%s, auth=%s).",
                self._database_name,
                self._container_name,
                self._auth_mode,
            )
        except Exception as exc:
            await self.disconnect()
            raise StorageException(
                f"Failed to connect to Azure Cosmos DB container '{self._database_name}/{self._container_name}'.",
                details={"reason": str(exc)},
            ) from exc

    async def disconnect(self) -> None:
        self._connected = False
        self._container_client = None
        if self._client is not None:
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None
        if self._credential is not None:
            try:
                await self._credential.close()
            except Exception:
                pass
            self._credential = None

    def _require_container(self) -> Any:
        if not self._connected or self._container_client is None:
            raise StorageException("Azure Cosmos DB adapter is not connected.")
        return self._container_client

    async def _seed_templates_if_needed(self) -> None:
        marker = await self.get_item("system", "templates_seeded")
        if marker:
            return
        for tpl in DEFAULT_STARTER_TEMPLATES:
            existing = await self.get_template(tpl["id"])
            if existing is None:
                await self.save_template(tpl)
        await self.put_item("system", "templates_seeded", {"seeded": True})

    async def health_check(self) -> StorageHealth:
        if not self._connected or self._container_client is None:
            return StorageHealth(
                backend=self.backend_name,
                status="configured" if self.is_configured() else "unconfigured",
                connected=False,
                details={
                    "database": self._database_name,
                    "container": self._container_name,
                    "auth_mode": self._auth_mode,
                },
            )
        try:
            await self._container_client.read()
            return StorageHealth(
                backend=self.backend_name,
                status="healthy",
                connected=True,
                details={
                    "database": self._database_name,
                    "container": self._container_name,
                    "auth_mode": self._auth_mode,
                },
            )
        except Exception as exc:
            return StorageHealth(
                backend=self.backend_name,
                status="unhealthy",
                connected=False,
                details={"error": str(exc)},
            )

    async def _query(
        self,
        query: str,
        parameters: List[Dict[str, Any]],
        partition_key: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        container = self._require_container()
        kwargs: Dict[str, Any] = {"query": query, "parameters": parameters}
        if partition_key is not None:
            kwargs["partition_key"] = partition_key
        results: List[Dict[str, Any]] = []
        async for item in container.query_items(**kwargs):
            results.append(item)
        return results

    async def _read_doc(self, collection: str, doc_id: str) -> Optional[Dict[str, Any]]:
        container = self._require_container()
        try:
            return await container.read_item(item=doc_id, partition_key=collection)
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise StorageException(f"Cosmos DB read failed: {exc}") from exc

    async def _delete_doc(self, collection: str, doc_id: str) -> bool:
        container = self._require_container()
        try:
            await container.delete_item(item=doc_id, partition_key=collection)
            return True
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                return False
            raise StorageException(f"Cosmos DB delete failed: {exc}") from exc

    # --- Generic Items ---
    async def put_item(
        self,
        collection: str,
        item_id: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        container = self._require_container()
        now = datetime.now(timezone.utc).isoformat()
        pk = f"item:{collection}"
        doc = {
            **data,
            "id": f"{collection}__{item_id}",
            "entity_id": item_id,
            "collection": pk,
            "updated_at": now,
            "created_at": data.get("created_at") or now,
        }
        await container.upsert_item(doc)
        return _clean_doc(doc)

    async def get_item(self, collection: str, item_id: str) -> Optional[Dict[str, Any]]:
        doc = await self._read_doc(f"item:{collection}", f"{collection}__{item_id}")
        return _clean_doc(doc) if doc else None

    async def list_items(
        self,
        collection: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = @pk ORDER BY c.updated_at DESC OFFSET @off LIMIT @lim",
            [
                {"name": "@pk", "value": f"item:{collection}"},
                {"name": "@off", "value": offset},
                {"name": "@lim", "value": limit},
            ],
            partition_key=f"item:{collection}",
        )
        return [_clean_doc(r) for r in rows]

    async def delete_item(self, collection: str, item_id: str) -> bool:
        return await self._delete_doc(f"item:{collection}", f"{collection}__{item_id}")

    # --- Skills ---
    async def save_skill(self, skill_data: Dict[str, Any]) -> Dict[str, Any]:
        container = self._require_container()
        now = datetime.now(timezone.utc).isoformat()
        slug = skill_data.get("slug") or slugify_skill_name(skill_data["name"])
        doc = {
            **skill_data,
            "id": skill_data["id"],
            "collection": "skills",
            "slug": slug,
            "created_at": skill_data.get("created_at") or now,
            "updated_at": now,
        }
        await container.upsert_item(doc)
        return _clean_doc(doc)

    async def get_skill(self, skill_id: str) -> Optional[Dict[str, Any]]:
        doc = await self._read_doc("skills", skill_id)
        return _clean_doc(doc) if doc else None

    async def list_skills(
        self,
        limit: int = 50,
        offset: int = 0,
        owner_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if owner_id is not None:
            rows = await self._query(
                "SELECT * FROM c WHERE c.collection = 'skills' AND c.owner_id = @uid ORDER BY c.updated_at DESC OFFSET @off LIMIT @lim",
                [
                    {"name": "@uid", "value": owner_id},
                    {"name": "@off", "value": offset},
                    {"name": "@lim", "value": limit},
                ],
                partition_key="skills",
            )
        else:
            rows = await self._query(
                "SELECT * FROM c WHERE c.collection = 'skills' ORDER BY c.updated_at DESC OFFSET @off LIMIT @lim",
                [
                    {"name": "@off", "value": offset},
                    {"name": "@lim", "value": limit},
                ],
                partition_key="skills",
            )
        return [_clean_doc(r) for r in rows]

    async def count_skills(self, owner_id: Optional[str] = None) -> int:
        if owner_id is not None:
            rows = await self._query(
                "SELECT VALUE COUNT(1) FROM c WHERE c.collection = 'skills' AND c.owner_id = @uid",
                [{"name": "@uid", "value": owner_id}],
                partition_key="skills",
            )
        else:
            rows = await self._query(
                "SELECT VALUE COUNT(1) FROM c WHERE c.collection = 'skills'",
                [],
                partition_key="skills",
            )
        return int(rows[0]) if rows else 0

    async def delete_skill(self, skill_id: str) -> bool:
        return await self._delete_doc("skills", skill_id)

    # --- Templates ---
    async def save_template(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        container = self._require_container()
        now = datetime.now(timezone.utc).isoformat()
        doc = {
            **template_data,
            "id": template_data["id"],
            "collection": "templates",
            "is_active": bool(template_data.get("is_active", True)),
            "sort_order": int(template_data.get("sort_order", 100)),
            "created_at": template_data.get("created_at") or now,
            "updated_at": now,
        }
        await container.upsert_item(doc)
        return _clean_doc(doc)

    async def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        doc = await self._read_doc("templates", template_id)
        return _clean_doc(doc) if doc else None

    async def list_templates(self, *, active_only: bool = True) -> List[Dict[str, Any]]:
        clause = "AND c.is_active = true" if active_only else ""
        rows = await self._query(
            f"SELECT * FROM c WHERE c.collection = 'templates' {clause} ORDER BY c.sort_order ASC",
            [],
            partition_key="templates",
        )
        cleaned = [_clean_doc(r) for r in rows]
        cleaned.sort(key=lambda x: (int(x.get("sort_order", 100)), str(x.get("title", ""))))
        return cleaned

    async def delete_template(self, template_id: str) -> bool:
        return await self._delete_doc("templates", template_id)

    # --- Users & OAuth ---
    def _format_user(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        user = _clean_doc(doc)
        pw_hash = user.get("password_hash", "")
        providers: List[str] = []
        if pw_hash and not str(pw_hash).startswith("oauth_only$"):
            providers.append("email")
        for p in user.get("oauth_providers") or []:
            if p not in providers:
                providers.append(p)
        if not providers:
            providers.append("email")
        user["auth_providers"] = providers
        user.setdefault("token_version", 1)
        return user

    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        container = self._require_container()
        email = user_data["email"].strip().lower()
        existing = await self.get_user_by_email(email)
        if existing is not None:
            raise ConflictException(f"An account with email '{email}' already exists.")
        now = datetime.now(timezone.utc).isoformat()
        doc = {
            **user_data,
            "id": user_data["id"],
            "collection": "users",
            "email": email,
            "is_active": bool(user_data.get("is_active", True)),
            "token_version": int(user_data.get("token_version", 1)),
            "oauth_providers": [],
            "oauth_links": {},
            "created_at": user_data.get("created_at") or now,
            "updated_at": now,
        }
        await container.create_item(doc)
        return self._format_user(doc)

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = 'users' AND c.email = @email",
            [{"name": "@email", "value": email.strip().lower()}],
            partition_key="users",
        )
        return self._format_user(rows[0]) if rows else None

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        doc = await self._read_doc("users", user_id)
        return self._format_user(doc) if doc else None

    async def get_user_by_oauth(
        self,
        provider: str,
        provider_user_id: str,
    ) -> Optional[Dict[str, Any]]:
        link = await self._read_doc("oauth_links", f"{provider}__{provider_user_id}")
        if not link:
            return None
        return await self.get_user_by_id(link["user_id"])

    async def link_oauth_account(
        self,
        *,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str,
        avatar_url: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        container = self._require_container()
        now = datetime.now(timezone.utc).isoformat()
        await container.upsert_item(
            {
                "id": f"{provider}__{provider_user_id}",
                "collection": "oauth_links",
                "provider": provider,
                "provider_user_id": provider_user_id,
                "user_id": user_id,
                "provider_email": provider_email,
                "updated_at": now,
            }
        )
        raw_user = await self._read_doc("users", user_id)
        if not raw_user:
            return None
        providers = list(raw_user.get("oauth_providers") or [])
        if provider not in providers:
            providers.append(provider)
        raw_user["oauth_providers"] = providers
        if avatar_url and not raw_user.get("avatar_url"):
            raw_user["avatar_url"] = avatar_url
        raw_user["updated_at"] = now
        await container.upsert_item(raw_user)
        return self._format_user(raw_user)

    async def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = 'users' ORDER BY c.created_at ASC OFFSET @off LIMIT @lim",
            [
                {"name": "@off", "value": offset},
                {"name": "@lim", "value": limit},
            ],
            partition_key="users",
        )
        return [self._format_user(r) for r in rows]

    async def update_user(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        container = self._require_container()
        raw_user = await self._read_doc("users", user_id)
        if not raw_user:
            return None
        for field in ("role", "is_active", "full_name", "password_hash", "avatar_url", "daily_limit", "token_version"):
            if field in updates:
                raw_user[field] = updates[field]
        if updates.get("bump_token_version"):
            raw_user["token_version"] = int(raw_user.get("token_version", 1)) + 1
        raw_user["updated_at"] = datetime.now(timezone.utc).isoformat()
        await container.upsert_item(raw_user)
        return self._format_user(raw_user)

    async def count_users(self) -> int:
        rows = await self._query(
            "SELECT VALUE COUNT(1) FROM c WHERE c.collection = 'users'",
            [],
            partition_key="users",
        )
        return int(rows[0]) if rows else 0

    # --- Token Replay & Session Revocation ---
    async def consume_token_jti(
        self,
        *,
        jti: str,
        purpose: str,
        expires_at: str,
        user_id: Optional[str] = None,
    ) -> bool:
        container = self._require_container()
        now = datetime.now(timezone.utc).isoformat()
        try:
            await container.create_item(
                {
                    "id": jti,
                    "collection": "consumed_tokens",
                    "jti": jti,
                    "purpose": purpose,
                    "user_id": user_id,
                    "expires_at": expires_at,
                    "created_at": now,
                }
            )
            return True
        except Exception as exc:
            if getattr(exc, "status_code", None) == 409:
                return False
            raise StorageException(f"Failed to consume token JTI: {exc}") from exc

    async def is_token_jti_consumed(
        self,
        jti: str,
        *,
        purpose: Optional[str] = None,
    ) -> bool:
        doc = await self._read_doc("consumed_tokens", jti)
        if not doc:
            return False
        now = datetime.now(timezone.utc).isoformat()
        if doc.get("expires_at", "") < now:
            return False
        if purpose and doc.get("purpose") != purpose:
            return False
        return True

    # --- Personal API Keys ---
    async def create_api_key(self, key_data: Dict[str, Any]) -> Dict[str, Any]:
        container = self._require_container()
        now = key_data.get("created_at") or datetime.now(timezone.utc).isoformat()
        doc = {
            "id": key_data["id"],
            "collection": "api_keys",
            "user_id": key_data["user_id"],
            "name": key_data["name"],
            "key_prefix": key_data["key_prefix"],
            "key_hash": key_data["key_hash"],
            "scopes": key_data.get("scopes") or ["skills:read"],
            "expires_at": key_data.get("expires_at"),
            "last_used_at": None,
            "is_active": True,
            "created_at": now,
        }
        await container.create_item(doc)
        out = _clean_doc(doc)
        out.pop("key_hash", None)
        return out

    async def get_api_key_by_hash(self, key_hash: str) -> Optional[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = 'api_keys' AND c.key_hash = @kh AND c.is_active = true",
            [{"name": "@kh", "value": key_hash}],
            partition_key="api_keys",
        )
        return _clean_doc(rows[0]) if rows else None

    async def list_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = 'api_keys' AND c.user_id = @uid ORDER BY c.created_at DESC",
            [{"name": "@uid", "value": user_id}],
            partition_key="api_keys",
        )
        results = []
        for r in rows:
            c = _clean_doc(r)
            c.pop("key_hash", None)
            results.append(c)
        return results

    async def revoke_api_key(self, key_id: str, user_id: str) -> bool:
        doc = await self._read_doc("api_keys", key_id)
        if not doc or doc.get("user_id") != user_id:
            return False
        return await self._delete_doc("api_keys", key_id)

    async def touch_api_key_usage(self, key_id: str) -> None:
        container = self._require_container()
        doc = await self._read_doc("api_keys", key_id)
        if doc:
            doc["last_used_at"] = datetime.now(timezone.utc).isoformat()
            await container.upsert_item(doc)

    # --- Audit Logs ---
    async def record_audit_log(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        container = self._require_container()
        now = entry.get("recorded_at") or datetime.now(timezone.utc).isoformat()
        seq_id = int(time.time() * 1000)
        doc = {
            "id": f"aud_{seq_id}_{uuid4().hex[:8]}",
            "numeric_id": seq_id,
            "collection": "audit_logs",
            "recorded_at": now,
            "request_id": entry.get("request_id", "-"),
            "actor_user_id": entry.get("actor_user_id"),
            "actor_email": entry.get("actor_email"),
            "action": entry["action"],
            "target_type": entry.get("target_type"),
            "target_id": entry.get("target_id"),
            "ip_address": entry.get("ip_address"),
            "status": entry.get("status", "success"),
            "details": entry.get("details") or {},
        }
        await container.create_item(doc)
        cleaned = _clean_doc(doc)
        cleaned["id"] = seq_id
        cleaned.pop("numeric_id", None)
        return cleaned

    async def list_audit_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        action: Optional[str] = None,
        actor_user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["c.collection = 'audit_logs'"]
        params: List[Dict[str, Any]] = [
            {"name": "@off", "value": offset},
            {"name": "@lim", "value": limit},
        ]
        if action:
            clauses.append("c.action = @act")
            params.append({"name": "@act", "value": action})
        if actor_user_id:
            clauses.append("c.actor_user_id = @uid")
            params.append({"name": "@uid", "value": actor_user_id})
        rows = await self._query(
            f"SELECT * FROM c WHERE {' AND '.join(clauses)} ORDER BY c.recorded_at DESC OFFSET @off LIMIT @lim",
            params,
            partition_key="audit_logs",
        )
        out = []
        for idx, r in enumerate(rows):
            c = _clean_doc(r)
            c["id"] = int(c.pop("numeric_id", idx + 1))
            out.append(c)
        return out

    # --- Token Usage ---
    async def record_token_usage(self, record: Dict[str, Any]) -> None:
        container = self._require_container()
        now = record.get("recorded_at") or datetime.now(timezone.utc).isoformat()
        seq_id = int(time.time() * 1000)
        doc = {
            **record,
            "id": f"tok_{seq_id}_{uuid4().hex[:8]}",
            "numeric_id": seq_id,
            "collection": "token_usage",
            "recorded_at": now,
        }
        await container.create_item(doc)

    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> Dict[str, Any]:
        if user_id is not None:
            rows = await self._query(
                "SELECT * FROM c WHERE c.collection = 'token_usage' AND c.user_id = @uid",
                [{"name": "@uid", "value": user_id}],
                partition_key="token_usage",
            )
        else:
            rows = await self._query(
                "SELECT * FROM c WHERE c.collection = 'token_usage'",
                [],
                partition_key="token_usage",
            )
        total_requests = len(rows)
        requests_with_usage = sum(1 for r in rows if r.get("total_tokens") is not None)
        prompt_toks = sum(int(r.get("prompt_tokens") or 0) for r in rows)
        comp_toks = sum(int(r.get("completion_tokens") or 0) for r in rows)
        total_toks = sum(int(r.get("total_tokens") or 0) for r in rows)
        est_cost = sum(float(r.get("estimated_cost_usd") or 0.0) for r in rows)
        return {
            "total_requests": total_requests,
            "requests_with_usage": requests_with_usage,
            "total_prompt_tokens": prompt_toks,
            "total_completion_tokens": comp_toks,
            "total_tokens": total_toks,
            "total_estimated_cost_usd": round(est_cost, 6),
        }

    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["c.collection = 'token_usage'"]
        params: List[Dict[str, Any]] = [
            {"name": "@off", "value": offset},
            {"name": "@lim", "value": limit},
        ]
        if user_id is not None:
            clauses.append("c.user_id = @uid")
            params.append({"name": "@uid", "value": user_id})
        if status in ("success", "failed"):
            clauses.append("c.status = @st")
            params.append({"name": "@st", "value": status})

        rows = await self._query(
            f"SELECT * FROM c WHERE {' AND '.join(clauses)} ORDER BY c.recorded_at DESC OFFSET @off LIMIT @lim",
            params,
            partition_key="token_usage",
        )
        out = []
        for idx, r in enumerate(rows):
            c = _clean_doc(r)
            c["id"] = int(c.pop("numeric_id", idx + 1))
            out.append(c)
        return out

    async def list_token_usage_since(self, *, since_iso: str) -> List[Dict[str, Any]]:
        rows = await self._query(
            "SELECT * FROM c WHERE c.collection = 'token_usage' AND c.recorded_at >= @since ORDER BY c.recorded_at ASC",
            [{"name": "@since", "value": since_iso}],
            partition_key="token_usage",
        )
        out = []
        for idx, r in enumerate(rows):
            c = _clean_doc(r)
            c["id"] = int(c.pop("numeric_id", idx + 1))
            out.append(c)
        return out

    async def count_user_requests_since(
        self,
        *,
        user_id: str,
        since_iso: str,
        request_type: str = "skill_generation",
        only_successful: bool = True,
    ) -> int:
        status_clause = "AND c.status = 'success'" if only_successful else ""
        rows = await self._query(
            f"SELECT VALUE COUNT(1) FROM c WHERE c.collection = 'token_usage' AND c.user_id = @uid AND c.request_type = @rt AND c.recorded_at >= @since {status_clause}",
            [
                {"name": "@uid", "value": user_id},
                {"name": "@rt", "value": request_type},
                {"name": "@since", "value": since_iso},
            ],
            partition_key="token_usage",
        )
        return int(rows[0]) if rows else 0
