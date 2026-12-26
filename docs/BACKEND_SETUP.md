# Backend Setup Instructions

## Prerequisites
- Python 3.11+ (verified with Python 3.12.10)
- `pip`

## Local Setup

1. Navigate to `backend/`:
   ```powershell
   cd backend
   ```
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies (including `azure-ai-inference`, `azure-identity`, and `aiohttp`):
   ```powershell
   pip install -r requirements.txt
   ```
4. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   To enable real AI skill generation, fill in `AZURE_AI_FOUNDRY_ENDPOINT`, `AZURE_AI_FOUNDRY_API_KEY` (or switch `AZURE_AI_AUTH_MODE=entra_id`), and `AZURE_AI_DEFAULT_DEPLOYMENT` in `backend/.env`.
5. Run the development server:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

## Verification & Tests

- Health endpoint: `http://127.0.0.1:8000/api/v1/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`
- Run automated tests (mocked AI responses, no paid Azure calls):
  ```powershell
  pytest -v
  ```

## Switching Storage Adapters
By default, `STORAGE_BACKEND=sqlite` persists skills and token usage locally in `./data/skillforge.db`.
When Azure Cosmos DB is provisioned in a future phase, set `STORAGE_BACKEND=cosmos` with `COSMOS_ENDPOINT`, `COSMOS_KEY`, `COSMOS_DATABASE`, and `COSMOS_CONTAINER`.
