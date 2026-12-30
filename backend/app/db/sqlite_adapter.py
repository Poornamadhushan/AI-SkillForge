"""Local SQLite implementation of the StorageAdapter interface."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite

from app.core.exceptions import ConflictException, StorageException
from app.core.logging import get_logger
from app.db.base import StorageAdapter, StorageHealth
from app.db.seed_templates import DEFAULT_STARTER_TEMPLATES
from app.schemas.skill import slugify_skill_name

logger = get_logger(__name__)


class SQLiteStorageAdapter(StorageAdapter):
    """Async SQLite storage adapter with WAL concurrency, indexes, and audit trails."""

    backend_name = "sqlite"

    def __init__(self, db_path: str) -> None:
        self._db_path = Path(db_path)
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = await aiosqlite.connect(str(self._db_path))
            self._conn.row_factory = aiosqlite.Row
            await self._conn.execute("PRAGMA journal_mode=WAL;")
            await self._conn.execute("PRAGMA synchronous=NORMAL;")
            await self._conn.execute("PRAGMA busy_timeout=5000;")
            await self._conn.execute("PRAGMA foreign_keys=ON;")
            await self._initialize_schema()
            logger.info("Connected to SQLite storage at %s", self._db_path)
        except Exception as exc:
            raise StorageException(
                "Failed to initialize SQLite storage.",
                details={"db_path": str(self._db_path), "reason": str(exc)},
            ) from exc

    async def _initialize_schema(self) -> None:
        assert self._conn is not None
        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS items (
                collection TEXT NOT NULL,
                item_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (collection, item_id)
            );

            CREATE INDEX IF NOT EXISTS idx_items_collection_updated
            ON items (collection, updated_at DESC);

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                daily_limit INTEGER,
                avatar_url TEXT,
                token_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_users_email
            ON users (email);

            CREATE TABLE IF NOT EXISTS user_oauth_accounts (
                provider TEXT NOT NULL,
                provider_user_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                provider_email TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (provider, provider_user_id)
            );

            CREATE INDEX IF NOT EXISTS idx_user_oauth_user_id
            ON user_oauth_accounts (user_id);

            CREATE TABLE IF NOT EXISTS consumed_tokens (
                jti TEXT PRIMARY KEY,
                purpose TEXT NOT NULL,
                user_id TEXT,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_consumed_tokens_expires
            ON consumed_tokens (expires_at);

            CREATE TABLE IF NOT EXISTS api_keys (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                key_prefix TEXT NOT NULL,
                key_hash TEXT NOT NULL UNIQUE,
                scopes_json TEXT NOT NULL DEFAULT '["skills:read"]',
                expires_at TEXT,
                last_used_at TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_api_keys_user
            ON api_keys (user_id, created_at DESC);

            CREATE INDEX IF NOT EXISTS idx_api_keys_hash
            ON api_keys (key_hash);

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                request_id TEXT NOT NULL,
                actor_user_id TEXT,
                actor_email TEXT,
                action TEXT NOT NULL,
                target_type TEXT,
                target_id TEXT,
                ip_address TEXT,
                status TEXT NOT NULL DEFAULT 'success',
                details_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE INDEX IF NOT EXISTS idx_audit_logs_recorded
            ON audit_logs (recorded_at DESC);

            CREATE INDEX IF NOT EXISTS idx_audit_logs_action
            ON audit_logs (action, recorded_at DESC);

            CREATE TABLE IF NOT EXISTS skills (
                id TEXT PRIMARY KEY,
                owner_id TEXT,
                name TEXT NOT NULL,
                slug TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                objective TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'draft',
                metadata_json TEXT,
                files_json TEXT NOT NULL DEFAULT '[]',
                generation_metadata_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_skills_updated
            ON skills (updated_at DESC);

            CREATE INDEX IF NOT EXISTS idx_skills_owner
            ON skills (owner_id, updated_at DESC);

            CREATE TABLE IF NOT EXISTS skill_templates (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT 'sparkles',
                summary TEXT NOT NULL,
                description TEXT NOT NULL,
                objective TEXT NOT NULL DEFAULT '',
                target_environment TEXT NOT NULL DEFAULT 'Generic AI Agent',
                capabilities_json TEXT NOT NULL DEFAULT '[]',
                input_requirements TEXT NOT NULL DEFAULT '',
                expected_output_format TEXT NOT NULL DEFAULT '',
                constraints TEXT NOT NULL DEFAULT '',
                security_requirements TEXT NOT NULL DEFAULT '',
                instructions_style TEXT NOT NULL DEFAULT 'step_by_step',
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 100,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS token_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                user_id TEXT,
                deployment TEXT NOT NULL,
                prompt_name TEXT NOT NULL,
                request_type TEXT NOT NULL DEFAULT 'skill_generation',
                status TEXT NOT NULL DEFAULT 'success',
                skill_name TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                estimated_cost_usd REAL,
                latency_ms REAL,
                error_code TEXT,
                error_message TEXT,
                recorded_at TEXT NOT NULL
            );
            """
        )

        # Incremental column migrations for users
        user_cols_cursor = await self._conn.execute("PRAGMA table_info(users);")
        user_cols = {row["name"] for row in await user_cols_cursor.fetchall()}
        if "daily_limit" not in user_cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN daily_limit INTEGER;")
        if "avatar_url" not in user_cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT;")
        if "token_version" not in user_cols:
            await self._conn.execute(
                "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1;"
            )

        # Incremental migration for token_usage columns
        cursor = await self._conn.execute("PRAGMA table_info(token_usage);")
        table_info = await cursor.fetchall()
        cols = {row["name"]: row for row in table_info}
        required_usage_cols = {
            "request_type",
            "user_id",
            "status",
            "skill_name",
            "latency_ms",
            "error_code",
            "error_message",
        }
        if (
            not required_usage_cols.issubset(cols.keys())
            or ("prompt_tokens" in cols and cols["prompt_tokens"]["notnull"] == 1)
        ):
            user_id_expr = "user_id" if "user_id" in cols else "NULL"
            request_type_expr = (
                "request_type" if "request_type" in cols else "'skill_generation'"
            )
            status_expr = "status" if "status" in cols else "'success'"
            skill_name_expr = "skill_name" if "skill_name" in cols else "NULL"
            latency_expr = "latency_ms" if "latency_ms" in cols else "NULL"
            err_code_expr = "error_code" if "error_code" in cols else "NULL"
            err_msg_expr = "error_message" if "error_message" in cols else "NULL"

            await self._conn.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS token_usage_v4 (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    user_id TEXT,
                    deployment TEXT NOT NULL,
                    prompt_name TEXT NOT NULL,
                    request_type TEXT NOT NULL DEFAULT 'skill_generation',
                    status TEXT NOT NULL DEFAULT 'success',
                    skill_name TEXT,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    total_tokens INTEGER,
                    estimated_cost_usd REAL,
                    latency_ms REAL,
                    error_code TEXT,
                    error_message TEXT,
                    recorded_at TEXT NOT NULL
                );
                INSERT INTO token_usage_v4 (
                    id, request_id, user_id, deployment, prompt_name, request_type,
                    status, skill_name, prompt_tokens, completion_tokens, total_tokens,
                    estimated_cost_usd, latency_ms, error_code, error_message, recorded_at
                )
                SELECT
                    id, request_id, {user_id_expr}, deployment, prompt_name, {request_type_expr},
                    {status_expr}, {skill_name_expr}, prompt_tokens, completion_tokens, total_tokens,
                    estimated_cost_usd, {latency_expr}, {err_code_expr}, {err_msg_expr}, recorded_at
                FROM token_usage;
                DROP TABLE token_usage;
                ALTER TABLE token_usage_v4 RENAME TO token_usage;
                """
            )

        # Ensure indexes exist on token_usage (after any table migration)
        await self._conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_token_usage_user_quota
            ON token_usage (user_id, request_type, status, recorded_at);

            CREATE INDEX IF NOT EXISTS idx_token_usage_recorded_at
            ON token_usage (recorded_at DESC);
            """
        )

        # Seed default starter templates once per database
        seed_cursor = await self._conn.execute(
            "SELECT 1 FROM items WHERE collection = 'system' AND item_id = 'templates_seeded';"
        )
        already_seeded = await seed_cursor.fetchone()
        if not already_seeded:
            now = datetime.now(timezone.utc).isoformat()
            for tpl in DEFAULT_STARTER_TEMPLATES:
                await self._conn.execute(
                    """
                    INSERT OR IGNORE INTO skill_templates (
                        id, title, category, icon, summary, description, objective,
                        target_environment, capabilities_json, input_requirements,
                        expected_output_format, constraints, security_requirements,
                        instructions_style, is_active, sort_order, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        tpl["id"],
                        tpl["title"],
                        tpl["category"],
                        tpl["icon"],
                        tpl["summary"],
                        tpl["description"],
                        tpl["objective"],
                        tpl["target_environment"],
                        json.dumps(tpl["capabilities"]),
                        tpl["input_requirements"],
                        tpl["expected_output_format"],
                        tpl["constraints"],
                        tpl["security_requirements"],
                        tpl["instructions_style"],
                        1 if tpl["is_active"] else 0,
                        tpl["sort_order"],
                        now,
                        now,
                    ),
                )
            await self._conn.execute(
                """
                INSERT INTO items (collection, item_id, payload, created_at, updated_at)
                VALUES ('system', 'templates_seeded', '{"seeded": true}', ?, ?);
                """,
                (now, now),
            )

        await self._conn.commit()

    async def disconnect(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
            logger.info("Disconnected from SQLite storage.")

    def _require_connection(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise StorageException("SQLite storage adapter is not connected.")
        return self._conn

    async def health_check(self) -> StorageHealth:
        try:
            conn = self._require_connection()
            cursor = await conn.execute("SELECT 1;")
            await cursor.fetchone()
            return StorageHealth(
                backend=self.backend_name,
                status="healthy",
                connected=True,
                details={"db_path": str(self._db_path)},
            )
        except Exception as exc:
            return StorageHealth(
                backend=self.backend_name,
                status="unhealthy",
                connected=False,
                details={"db_path": str(self._db_path), "error": str(exc)},
            )

    async def put_item(
        self,
        collection: str,
        item_id: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        record = {**data, "id": item_id, "updated_at": now}
        record.setdefault("created_at", now)
        payload = json.dumps(record)

        await conn.execute(
            """
            INSERT INTO items (collection, item_id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(collection, item_id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at;
            """,
            (collection, item_id, payload, record["created_at"], now),
        )
        await conn.commit()
        return record

    async def get_item(
        self,
        collection: str,
        item_id: str,
    ) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT payload FROM items WHERE collection = ? AND item_id = ?;",
            (collection, item_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return json.loads(row["payload"])

    async def list_items(
        self,
        collection: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            """
            SELECT payload FROM items
            WHERE collection = ?
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?;
            """,
            (collection, limit, offset),
        )
        rows = await cursor.fetchall()
        return [json.loads(row["payload"]) for row in rows]

    async def delete_item(self, collection: str, item_id: str) -> bool:
        conn = self._require_connection()
        cursor = await conn.execute(
            "DELETE FROM items WHERE collection = ? AND item_id = ?;",
            (collection, item_id),
        )
        await conn.commit()
        return cursor.rowcount > 0

    def _row_to_skill_dict(self, row: aiosqlite.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "name": row["name"],
            "slug": row["slug"],
            "category": row["category"],
            "description": row["description"],
            "objective": row["objective"],
            "status": row["status"],
            "metadata": json.loads(row["metadata_json"]) if row["metadata_json"] else None,
            "files": json.loads(row["files_json"]) if row["files_json"] else [],
            "generation_metadata": (
                json.loads(row["generation_metadata_json"])
                if row["generation_metadata_json"]
                else None
            ),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def save_skill(self, skill_data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        created_at = skill_data.get("created_at") or now
        updated_at = now
        slug = skill_data.get("slug") or slugify_skill_name(skill_data["name"])

        record = {
            **skill_data,
            "slug": slug,
            "created_at": created_at,
            "updated_at": updated_at,
        }

        await conn.execute(
            """
            INSERT INTO skills (
                id, owner_id, name, slug, category, description, objective, status,
                metadata_json, files_json, generation_metadata_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                owner_id = excluded.owner_id,
                name = excluded.name,
                slug = excluded.slug,
                category = excluded.category,
                description = excluded.description,
                objective = excluded.objective,
                status = excluded.status,
                metadata_json = excluded.metadata_json,
                files_json = excluded.files_json,
                generation_metadata_json = excluded.generation_metadata_json,
                updated_at = excluded.updated_at;
            """,
            (
                record["id"],
                record.get("owner_id"),
                record["name"],
                slug,
                record["category"],
                record["description"],
                record.get("objective", ""),
                record.get("status", "draft"),
                json.dumps(record["metadata"]) if record.get("metadata") is not None else None,
                json.dumps(record.get("files", [])),
                (
                    json.dumps(record["generation_metadata"])
                    if record.get("generation_metadata") is not None
                    else None
                ),
                created_at,
                updated_at,
            ),
        )
        await conn.commit()
        return record

    async def get_skill(self, skill_id: str) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute("SELECT * FROM skills WHERE id = ?;", (skill_id,))
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_skill_dict(row)

    async def list_skills(
        self,
        limit: int = 50,
        offset: int = 0,
        owner_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        if owner_id is not None:
            cursor = await conn.execute(
                """
                SELECT * FROM skills
                WHERE owner_id = ?
                ORDER BY updated_at DESC
                LIMIT ? OFFSET ?;
                """,
                (owner_id, limit, offset),
            )
        else:
            cursor = await conn.execute(
                """
                SELECT * FROM skills
                ORDER BY updated_at DESC
                LIMIT ? OFFSET ?;
                """,
                (limit, offset),
            )
        rows = await cursor.fetchall()
        return [self._row_to_skill_dict(row) for row in rows]

    async def count_skills(self, owner_id: Optional[str] = None) -> int:
        conn = self._require_connection()
        if owner_id is not None:
            cursor = await conn.execute(
                "SELECT COUNT(*) AS cnt FROM skills WHERE owner_id = ?;",
                (owner_id,),
            )
        else:
            cursor = await conn.execute("SELECT COUNT(*) AS cnt FROM skills;")
        row = await cursor.fetchone()
        return int(row["cnt"] or 0)

    async def delete_skill(self, skill_id: str) -> bool:
        conn = self._require_connection()
        cursor = await conn.execute("DELETE FROM skills WHERE id = ?;", (skill_id,))
        await conn.commit()
        return cursor.rowcount > 0

    def _row_to_template_dict(self, row: aiosqlite.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "category": row["category"],
            "icon": row["icon"],
            "summary": row["summary"],
            "description": row["description"],
            "objective": row["objective"],
            "target_environment": row["target_environment"],
            "capabilities": json.loads(row["capabilities_json"] or "[]"),
            "input_requirements": row["input_requirements"],
            "expected_output_format": row["expected_output_format"],
            "constraints": row["constraints"],
            "security_requirements": row["security_requirements"],
            "instructions_style": row["instructions_style"],
            "is_active": bool(row["is_active"]),
            "sort_order": int(row["sort_order"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def save_template(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        created_at = template_data.get("created_at") or now
        record = {
            **template_data,
            "is_active": bool(template_data.get("is_active", True)),
            "sort_order": int(template_data.get("sort_order", 100)),
            "created_at": created_at,
            "updated_at": now,
        }
        await conn.execute(
            """
            INSERT INTO skill_templates (
                id, title, category, icon, summary, description, objective,
                target_environment, capabilities_json, input_requirements,
                expected_output_format, constraints, security_requirements,
                instructions_style, is_active, sort_order, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                category = excluded.category,
                icon = excluded.icon,
                summary = excluded.summary,
                description = excluded.description,
                objective = excluded.objective,
                target_environment = excluded.target_environment,
                capabilities_json = excluded.capabilities_json,
                input_requirements = excluded.input_requirements,
                expected_output_format = excluded.expected_output_format,
                constraints = excluded.constraints,
                security_requirements = excluded.security_requirements,
                instructions_style = excluded.instructions_style,
                is_active = excluded.is_active,
                sort_order = excluded.sort_order,
                updated_at = excluded.updated_at;
            """,
            (
                record["id"],
                record["title"],
                record["category"],
                record.get("icon", "sparkles"),
                record["summary"],
                record["description"],
                record.get("objective", ""),
                record.get("target_environment", "Generic AI Agent"),
                json.dumps(record.get("capabilities", [])),
                record.get("input_requirements", ""),
                record.get("expected_output_format", ""),
                record.get("constraints", ""),
                record.get("security_requirements", ""),
                record.get("instructions_style", "step_by_step"),
                1 if record["is_active"] else 0,
                record["sort_order"],
                created_at,
                now,
            ),
        )
        await conn.commit()
        return record

    async def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM skill_templates WHERE id = ?;",
            (template_id,),
        )
        row = await cursor.fetchone()
        return self._row_to_template_dict(row) if row else None

    async def list_templates(self, *, active_only: bool = True) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        where = "WHERE is_active = 1" if active_only else ""
        cursor = await conn.execute(
            f"SELECT * FROM skill_templates {where} ORDER BY sort_order ASC, title ASC;"
        )
        rows = await cursor.fetchall()
        return [self._row_to_template_dict(row) for row in rows]

    async def delete_template(self, template_id: str) -> bool:
        conn = self._require_connection()
        cursor = await conn.execute(
            "DELETE FROM skill_templates WHERE id = ?;",
            (template_id,),
        )
        await conn.commit()
        return cursor.rowcount > 0

    def _row_to_user_dict(
        self,
        row: aiosqlite.Row,
        oauth_providers: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        password_hash = row["password_hash"]
        providers: List[str] = []
        if password_hash and not password_hash.startswith("oauth_only$"):
            providers.append("email")
        for p in oauth_providers or []:
            if p not in providers:
                providers.append(p)
        if not providers:
            providers.append("email")

        row_keys = row.keys()
        token_ver = (
            int(row["token_version"])
            if "token_version" in row_keys and row["token_version"] is not None
            else 1
        )

        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "role": row["role"],
            "password_hash": password_hash,
            "is_active": bool(row["is_active"]),
            "daily_limit": row["daily_limit"],
            "avatar_url": row["avatar_url"] if "avatar_url" in row_keys else None,
            "token_version": token_ver,
            "auth_providers": providers,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def _get_oauth_providers_for_user(self, user_id: str) -> List[str]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT provider FROM user_oauth_accounts WHERE user_id = ? ORDER BY created_at ASC;",
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [str(r["provider"]) for r in rows]

    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        record = {
            **user_data,
            "is_active": bool(user_data.get("is_active", True)),
            "daily_limit": user_data.get("daily_limit"),
            "avatar_url": user_data.get("avatar_url"),
            "token_version": int(user_data.get("token_version", 1)),
            "created_at": user_data.get("created_at") or now,
            "updated_at": now,
        }
        try:
            await conn.execute(
                """
                INSERT INTO users (
                    id, email, full_name, role, password_hash, is_active,
                    daily_limit, avatar_url, token_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    record["id"],
                    record["email"],
                    record["full_name"],
                    record["role"],
                    record["password_hash"],
                    1 if record["is_active"] else 0,
                    record["daily_limit"],
                    record["avatar_url"],
                    record["token_version"],
                    record["created_at"],
                    record["updated_at"],
                ),
            )
            await conn.commit()
        except aiosqlite.IntegrityError as exc:
            raise ConflictException(
                f"An account with email '{record['email']}' already exists."
            ) from exc
        fetched = await self.get_user_by_id(record["id"])
        return fetched if fetched is not None else record

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM users WHERE email = ?;",
            (email.strip().lower(),),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        providers = await self._get_oauth_providers_for_user(row["id"])
        return self._row_to_user_dict(row, providers)

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute("SELECT * FROM users WHERE id = ?;", (user_id,))
        row = await cursor.fetchone()
        if row is None:
            return None
        providers = await self._get_oauth_providers_for_user(row["id"])
        return self._row_to_user_dict(row, providers)

    async def get_user_by_oauth(
        self,
        provider: str,
        provider_user_id: str,
    ) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            """
            SELECT user_id FROM user_oauth_accounts
            WHERE provider = ? AND provider_user_id = ?;
            """,
            (provider, provider_user_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return await self.get_user_by_id(row["user_id"])

    async def link_oauth_account(
        self,
        *,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str,
        avatar_url: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        await conn.execute(
            """
            INSERT INTO user_oauth_accounts (
                provider, provider_user_id, user_id, provider_email, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider, provider_user_id) DO UPDATE SET
                user_id = excluded.user_id,
                provider_email = excluded.provider_email,
                updated_at = excluded.updated_at;
            """,
            (provider, provider_user_id, user_id, provider_email, now, now),
        )
        if avatar_url:
            await conn.execute(
                """
                UPDATE users
                SET avatar_url = COALESCE(NULLIF(avatar_url, ''), ?), updated_at = ?
                WHERE id = ?;
                """,
                (avatar_url, now, user_id),
            )
        await conn.commit()
        return await self.get_user_by_id(user_id)

    async def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM users ORDER BY created_at ASC LIMIT ? OFFSET ?;",
            (limit, offset),
        )
        rows = await cursor.fetchall()
        oauth_cursor = await conn.execute(
            "SELECT user_id, provider FROM user_oauth_accounts ORDER BY created_at ASC;"
        )
        oauth_map: Dict[str, List[str]] = {}
        for orow in await oauth_cursor.fetchall():
            oauth_map.setdefault(orow["user_id"], []).append(str(orow["provider"]))
        return [self._row_to_user_dict(row, oauth_map.get(row["id"])) for row in rows]

    async def update_user(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        existing = await self.get_user_by_id(user_id)
        if existing is None:
            return None

        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        role = updates.get("role", existing["role"])
        is_active = updates.get("is_active", existing["is_active"])
        full_name = updates.get("full_name", existing["full_name"])
        password_hash = updates.get("password_hash", existing["password_hash"])
        avatar_url = (
            updates["avatar_url"] if "avatar_url" in updates else existing.get("avatar_url")
        )
        daily_limit = (
            updates["daily_limit"] if "daily_limit" in updates else existing["daily_limit"]
        )
        token_version = int(updates.get("token_version", existing.get("token_version", 1)))
        if updates.get("bump_token_version"):
            token_version = int(existing.get("token_version", 1)) + 1

        await conn.execute(
            """
            UPDATE users
            SET role = ?, is_active = ?, full_name = ?, password_hash = ?,
                avatar_url = ?, daily_limit = ?, token_version = ?, updated_at = ?
            WHERE id = ?;
            """,
            (
                role,
                1 if is_active else 0,
                full_name,
                password_hash,
                avatar_url,
                daily_limit,
                token_version,
                now,
                user_id,
            ),
        )
        await conn.commit()
        return await self.get_user_by_id(user_id)

    async def count_users(self) -> int:
        conn = self._require_connection()
        cursor = await conn.execute("SELECT COUNT(*) AS cnt FROM users;")
        row = await cursor.fetchone()
        return int(row["cnt"] or 0)

    # --- Token Replay & Session Revocation ---
    async def consume_token_jti(
        self,
        *,
        jti: str,
        purpose: str,
        expires_at: str,
        user_id: Optional[str] = None,
    ) -> bool:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        # Opportunistically clean up expired token rows
        await conn.execute("DELETE FROM consumed_tokens WHERE expires_at < ?;", (now,))
        try:
            await conn.execute(
                """
                INSERT INTO consumed_tokens (jti, purpose, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (jti, purpose, user_id, expires_at, now),
            )
            await conn.commit()
            return True
        except aiosqlite.IntegrityError:
            await conn.commit()
            return False

    async def is_token_jti_consumed(
        self,
        jti: str,
        *,
        purpose: Optional[str] = None,
    ) -> bool:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        if purpose:
            cursor = await conn.execute(
                """
                SELECT 1 FROM consumed_tokens
                WHERE jti = ? AND purpose = ? AND expires_at >= ?;
                """,
                (jti, purpose, now),
            )
        else:
            cursor = await conn.execute(
                "SELECT 1 FROM consumed_tokens WHERE jti = ? AND expires_at >= ?;",
                (jti, now),
            )
        return (await cursor.fetchone()) is not None

    # --- Personal API Keys ---
    def _row_to_api_key_dict(self, row: aiosqlite.Row, *, include_hash: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "id": row["id"],
            "user_id": row["user_id"],
            "name": row["name"],
            "key_prefix": row["key_prefix"],
            "scopes": json.loads(row["scopes_json"] or '["skills:read"]'),
            "expires_at": row["expires_at"],
            "last_used_at": row["last_used_at"],
            "is_active": bool(row["is_active"]),
            "created_at": row["created_at"],
        }
        if include_hash:
            payload["key_hash"] = row["key_hash"]
        return payload

    async def create_api_key(self, key_data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self._require_connection()
        now = key_data.get("created_at") or datetime.now(timezone.utc).isoformat()
        scopes = key_data.get("scopes") or ["skills:read"]
        await conn.execute(
            """
            INSERT INTO api_keys (
                id, user_id, name, key_prefix, key_hash, scopes_json,
                expires_at, last_used_at, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                key_data["id"],
                key_data["user_id"],
                key_data["name"],
                key_data["key_prefix"],
                key_data["key_hash"],
                json.dumps(scopes),
                key_data.get("expires_at"),
                None,
                1,
                now,
            ),
        )
        await conn.commit()
        cursor = await conn.execute("SELECT * FROM api_keys WHERE id = ?;", (key_data["id"],))
        row = await cursor.fetchone()
        assert row is not None
        return self._row_to_api_key_dict(row, include_hash=False)

    async def get_api_key_by_hash(self, key_hash: str) -> Optional[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM api_keys WHERE key_hash = ? AND is_active = 1;",
            (key_hash,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_api_key_dict(row, include_hash=True)

    async def list_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM api_keys WHERE user_id = ? ORDER BY created_at DESC;",
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [self._row_to_api_key_dict(row, include_hash=False) for row in rows]

    async def revoke_api_key(self, key_id: str, user_id: str) -> bool:
        conn = self._require_connection()
        cursor = await conn.execute(
            "DELETE FROM api_keys WHERE id = ? AND user_id = ?;",
            (key_id, user_id),
        )
        await conn.commit()
        return cursor.rowcount > 0

    async def touch_api_key_usage(self, key_id: str) -> None:
        conn = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        await conn.execute(
            "UPDATE api_keys SET last_used_at = ? WHERE id = ?;",
            (now, key_id),
        )
        await conn.commit()

    # --- Security & Governance Audit Logs ---
    async def record_audit_log(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        conn = self._require_connection()
        now = entry.get("recorded_at") or datetime.now(timezone.utc).isoformat()
        details_obj = entry.get("details") or {}
        cursor = await conn.execute(
            """
            INSERT INTO audit_logs (
                recorded_at, request_id, actor_user_id, actor_email, action,
                target_type, target_id, ip_address, status, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                now,
                entry.get("request_id", "-"),
                entry.get("actor_user_id"),
                entry.get("actor_email"),
                entry["action"],
                entry.get("target_type"),
                entry.get("target_id"),
                entry.get("ip_address"),
                entry.get("status", "success"),
                json.dumps(details_obj),
            ),
        )
        await conn.commit()
        return {
            "id": int(cursor.lastrowid or 0),
            "recorded_at": now,
            "request_id": entry.get("request_id", "-"),
            "actor_user_id": entry.get("actor_user_id"),
            "actor_email": entry.get("actor_email"),
            "action": entry["action"],
            "target_type": entry.get("target_type"),
            "target_id": entry.get("target_id"),
            "ip_address": entry.get("ip_address"),
            "status": entry.get("status", "success"),
            "details": details_obj,
        }

    async def list_audit_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        action: Optional[str] = None,
        actor_user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        clauses: List[str] = []
        params: List[Any] = []
        if action:
            clauses.append("action = ?")
            params.append(action)
        if actor_user_id:
            clauses.append("actor_user_id = ?")
            params.append(actor_user_id)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend([limit, offset])
        cursor = await conn.execute(
            f"""
            SELECT * FROM audit_logs
            {where}
            ORDER BY id DESC
            LIMIT ? OFFSET ?;
            """,
            tuple(params),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": int(r["id"]),
                "recorded_at": r["recorded_at"],
                "request_id": r["request_id"],
                "actor_user_id": r["actor_user_id"],
                "actor_email": r["actor_email"],
                "action": r["action"],
                "target_type": r["target_type"],
                "target_id": r["target_id"],
                "ip_address": r["ip_address"],
                "status": r["status"],
                "details": json.loads(r["details_json"] or "{}"),
            }
            for r in rows
        ]

    # --- Token Usage, Analytics & Logs ---
    async def record_token_usage(self, record: Dict[str, Any]) -> None:
        conn = self._require_connection()
        now = record.get("recorded_at") or datetime.now(timezone.utc).isoformat()
        await conn.execute(
            """
            INSERT INTO token_usage (
                request_id, user_id, deployment, prompt_name, request_type,
                status, skill_name, prompt_tokens, completion_tokens, total_tokens,
                estimated_cost_usd, latency_ms, error_code, error_message, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                record.get("request_id", "-"),
                record.get("user_id"),
                record.get("deployment", "unconfigured"),
                record.get("prompt_name", "unknown"),
                record.get("request_type", "skill_generation"),
                record.get("status", "success"),
                record.get("skill_name"),
                record.get("prompt_tokens"),
                record.get("completion_tokens"),
                record.get("total_tokens"),
                record.get("estimated_cost_usd"),
                record.get("latency_ms"),
                record.get("error_code"),
                record.get("error_message"),
                now,
            ),
        )
        await conn.commit()

    async def get_token_usage_summary(self, *, user_id: Optional[str] = None) -> Dict[str, Any]:
        conn = self._require_connection()
        where = "WHERE user_id = ?" if user_id is not None else ""
        params = (user_id,) if user_id is not None else ()
        cursor = await conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_requests,
                SUM(CASE WHEN total_tokens IS NOT NULL THEN 1 ELSE 0 END) AS requests_with_usage,
                COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
                COALESCE(SUM(completion_tokens), 0) AS total_completion_tokens,
                COALESCE(SUM(total_tokens), 0) AS total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0.0) AS total_estimated_cost_usd
            FROM token_usage
            {where};
            """,
            params,
        )
        row = await cursor.fetchone()
        return {
            "total_requests": int(row["total_requests"] or 0),
            "requests_with_usage": int(row["requests_with_usage"] or 0),
            "total_prompt_tokens": int(row["total_prompt_tokens"] or 0),
            "total_completion_tokens": int(row["total_completion_tokens"] or 0),
            "total_tokens": int(row["total_tokens"] or 0),
            "total_estimated_cost_usd": round(float(row["total_estimated_cost_usd"] or 0.0), 6),
        }

    async def list_token_usage_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        clauses: List[str] = []
        params: List[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            params.append(user_id)
        if status in ("success", "failed"):
            clauses.append("status = ?")
            params.append(status)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend([limit, offset])
        cursor = await conn.execute(
            f"""
            SELECT * FROM token_usage
            {where}
            ORDER BY id DESC
            LIMIT ? OFFSET ?;
            """,
            tuple(params),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def list_token_usage_since(self, *, since_iso: str) -> List[Dict[str, Any]]:
        conn = self._require_connection()
        cursor = await conn.execute(
            "SELECT * FROM token_usage WHERE recorded_at >= ? ORDER BY recorded_at ASC;",
            (since_iso,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def count_user_requests_since(
        self,
        *,
        user_id: str,
        since_iso: str,
        request_type: str = "skill_generation",
        only_successful: bool = True,
    ) -> int:
        conn = self._require_connection()
        status_clause = "AND status = 'success'" if only_successful else ""
        cursor = await conn.execute(
            f"""
            SELECT COUNT(*) AS cnt FROM token_usage
            WHERE user_id = ? AND request_type = ? AND recorded_at >= ? {status_clause};
            """,
            (user_id, request_type, since_iso),
        )
        row = await cursor.fetchone()
        return int(row["cnt"] or 0)
