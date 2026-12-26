# Azure AI Foundry Configuration Guide

AI SkillForge connects to Microsoft Azure AI Foundry using the official `azure-ai-inference` SDK (`ChatCompletionsClient` via `azure.ai.inference.aio`).

## 1. Required Backend Environment Variables

Add these values to `backend/.env` (never place keys in `frontend/.env` or commit `.env` files):

| Variable | Required | Description |
|----------|----------|-------------|
| `AZURE_AI_FOUNDRY_ENDPOINT` | Yes | Foundry model endpoint (e.g. `https://<resource>.services.ai.azure.com/models`, `https://<dep>.<region>.models.ai.azure.com`, or `https://<resource>.openai.azure.com`) |
| `AZURE_AI_AUTH_MODE` | Yes | `api_key` (default) or `entra_id` (`DefaultAzureCredential`) |
| `AZURE_AI_FOUNDRY_API_KEY` | When `api_key` | Model or resource API key |
| `AZURE_AI_DEFAULT_DEPLOYMENT` | Yes | Single configured deployment/model name (e.g. `gpt-4o-mini`) |
| `AZURE_AI_FOUNDRY_PROJECT_NAME` | Optional | Project label for diagnostics |
| `AZURE_AI_FOUNDRY_API_VERSION` | Optional | API version header (default `2024-05-01-preview`) |

## 2. Budget & Guardrail Controls

Configure these settings in `backend/.env` to keep generation predictable and cost-efficient:

| Variable | Default | Purpose |
|----------|---------|---------|
| `AZURE_AI_REQUEST_TIMEOUT_SECONDS` | `45.0` | Request timeout per attempt |
| `AZURE_AI_MAX_RETRIES` | `2` | Bounded retries for 429/5xx/network errors only |
| `AZURE_AI_MAX_COMPLETION_TOKENS` | `3500` | Caps output tokens per generation request |
| `AZURE_AI_TEMPERATURE` | `0.2` | Low temperature for structured JSON reliability |
| `AI_MAX_PROMPT_CHARS` | `12000` | Rejects oversized prompts before calling Azure |
| `AI_TOKEN_TRACKING_ENABLED` | `true` | Stores actual returned token counts in SQLite |
| `AI_INPUT_COST_PER_1K_TOKENS_USD` | `0.0` | Configurable input price for **estimated** cost |
| `AI_OUTPUT_COST_PER_1K_TOKENS_USD` | `0.0` | Configurable output price for **estimated** cost |

> **Important:** Application-level token caps and cost estimates do **not** enforce Azure billing limits. Configure spending limits and alerts directly in the Azure Portal.
