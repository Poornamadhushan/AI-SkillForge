# AI SkillForge — Architecture Documentation

## 1. Architectural Principles

AI SkillForge separates presentation, API transport, domain services, AI provider integration, and persistence adapters so each layer evolves independently.

```
+--------------------------------------------------------------+
|                  Frontend (React + TS + Vite)                |
|  Landing | Auth | Dashboard | Skill Generator | ZIP Export   |
+------------------------------+-------------------------------+
                               | HTTP / JSON / Blob (/api/v1)
+------------------------------v-------------------------------+
|                   Backend (FastAPI + Pydantic)               |
|  CORS + Request-ID Middleware + Centralized Error Handling   |
|  API v1: /health | /system | /ai | /skills (/generate,/export)|
+---------------+------------------------------+---------------+
                |                              |
+---------------v--------------+  +------------v---------------+
|   Azure AI Foundry Engine    |  |  Interchangeable Storage   |
|  - FoundryConfig             |  |  - StorageAdapter (ABC)    |
|  - AzureFoundryClient        |  |  - SQLiteStorageAdapter    |
|    (azure-ai-inference)      |  |    (skills, items, usage)  |
|  - SkillGeneratorEngine      |  |  - CosmosDBStorageAdapter  |
|  - PromptRegistry (v2.0.0)   |  |    (interface ready)       |
|  - TokenUsageTracker         |  +----------------------------+
+------------------------------+
```

## 2. Backend Layers (`backend/app/`)

- **`core/config.py`**: Typed settings via `pydantic-settings` covering server, SQLite/Cosmos, Azure AI Foundry endpoint/auth/timeouts/retries/token limits, and configurable cost-estimate rates.
- **`core/exceptions.py`**: Translates domain, validation, configuration, AI provider (`401`/`404`/`504`/`502`), and output-validation errors into uniform JSON error envelopes.
- **`ai/`**:
  - `AzureFoundryClient`: Async inference client powered by `azure.ai.inference.aio.ChatCompletionsClient` supporting API key (`AzureKeyCredential`) and Entra ID (`DefaultAzureCredential`).
  - `SkillGeneratorEngine`: Renders `skill_blueprint` v2.0.0, enforces prompt character caps, requests JSON output, validates `GeneratedSkillOutput` (`SKILL.md` YAML frontmatter, required sections, safe paths), and records real token usage via `TokenUsageTracker`.
- **`services/skill_service.py`**: Orchestrates skill generation, persistence, updates, deletion, and traversal-safe ZIP archive export.
- **`db/`**: `SQLiteStorageAdapter` (`skills`, `items`, `token_usage` tables) and `CosmosDBStorageAdapter` sharing the `StorageAdapter` ABC.

## 3. Frontend Architecture (`frontend/src/`)

- **`pages/SkillsWorkspacePage.tsx`**: Unified workspace for **Generate New Skill**, **Saved Skills**, and **Manual Draft**.
- **`components/skills/SkillGeneratorForm.tsx`**: Validated requirements form with progressive disclosure for advanced agent settings and generation status feedback.
- **`components/skills/SkillPackagePreview.tsx`**: File tree browser, GFM Markdown renderer (`react-markdown` + `remark-gfm`), raw source toggle, copy button, save/regenerate actions, and ZIP export trigger.
