"""Foundation tests for AI SkillForge backend."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings, get_settings
from app.db.cosmos_adapter import CosmosDBStorageAdapter
from app.db.factory import create_storage_adapter
from app.db.sqlite_adapter import SQLiteStorageAdapter
from app.main import create_application


def test_health_and_system_endpoints(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_skillforge.db"
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "")
    monkeypatch.setenv("AZURE_AI_DEFAULT_DEPLOYMENT", "")

    get_settings.cache_clear()
    app = create_application()

    with TestClient(app) as client:
        # Public health endpoint
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["data"]["status"] == "healthy"
        assert body["data"]["storage"]["backend"] == "sqlite"
        assert body["data"]["storage"]["connected"] is True
        assert body["data"]["ai_integration"]["live_execution_enabled"] is False

        # Protected endpoints reject unauthenticated callers
        assert client.get("/api/v1/system/status").status_code == 401

        # First registered user receives admin role
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "admin@skillforge.test",
                "full_name": "Admin User",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["data"]["access_token"]
        assert reg.json()["data"]["user"]["role"] == "admin"
        headers = {"Authorization": f"Bearer {token}"}

        sys_res = client.get("/api/v1/system/status", headers=headers)
        assert sys_res.status_code == 200
        sys_body = sys_res.json()["data"]
        assert sys_body["prompt_templates_count"] >= 2
        assert sys_body["capabilities"]["live_ai_calls_enabled"] is False
        assert sys_body["capabilities"]["rbac_enabled"] is True

        prompts_res = client.get("/api/v1/ai/prompts", headers=headers)
        assert prompts_res.status_code == 200
        names = [p["name"] for p in prompts_res.json()["data"]]
        assert "skill_blueprint" in names
        assert "skill_evaluator" in names

        usage_res = client.get("/api/v1/ai/usage", headers=headers)
        assert usage_res.status_code == 200
        assert usage_res.json()["data"]["total_tokens"] == 0


def test_storage_factory_adapters() -> None:
    sqlite_settings = Settings(storage_backend="sqlite", sqlite_db_path="./data/test.db")
    assert isinstance(create_storage_adapter(sqlite_settings), SQLiteStorageAdapter)

    cosmos_settings = Settings(storage_backend="cosmos")
    adapter = create_storage_adapter(cosmos_settings)
    assert isinstance(adapter, CosmosDBStorageAdapter)
    assert adapter.is_configured() is False
