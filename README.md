# AI SkillForge

**AI SkillForge** is an AI Skill Generation SaaS platform with a clean **End-User Skill Studio** and a separate **Admin Operations & Governance Console**, powered by **Microsoft Azure AI Foundry**.

## Two Distinct Experiences

### 1. User Skill Studio (`/app`)
Designed for everyday users with zero infrastructure or token jargon:
- **Create a Skill (`/app`)**: Single prompt box + optional advanced options, pre-fillable from **Starter Templates** (*Code Reviewer*, *API Doc Writer*, *Unit Test Generator*, *Security Auditor*, *Database & SQL Designer*, *Release Notes Writer*).
- **Daily Allowance Counter**: Friendly remaining allowance (`"7 of 10 left today"`) instead of raw token metrics.
- **My Skills Library (`/app/skills`)**: Search, category filter, status filter (`generated`, `edited`, `draft`), and manual skill authoring.
- **Inline File Editor & Quality Check (`/app/skills/:id`)**: Preview rendered Markdown, edit `SKILL.md` / `README.md` / package files inline, run structural quality checks + optional AI suggestions, and **Download ZIP**.

### 2. Admin Panel (`/admin`)
Dedicated operations console restricted to administrators:
- **Overview (`/admin`)**: Total users, saved skills, generations today, failures today, and 30-day token & estimated cost KPIs + 14-day activity chart.
- **Users & Quotas (`/admin/users`)**: Search accounts, change roles (`user` ↔ `admin`), suspend/activate accounts, and set custom per-user daily generation limits.
- **Usage & Cost Analytics (`/admin/analytics`)**: 7d / 14d / 30d daily token & estimated cost charts and per-user usage breakdown.
- **Skill Moderation (`/admin/skills`)**: Search, inspect files, and remove any user's skill across the platform.
- **Starter Templates (`/admin/templates`)**: Create, edit, reorder, show/hide, or delete starter templates shown to users.
- **Generation Logs (`/admin/logs`)**: Filter succeeded/failed AI requests with latency, deployment, and error code/message details for troubleshooting.
- **Platform Settings & System Status (`/admin/settings`)**: Live UI controls for open sign-ups, default daily limit, max completion tokens, AI quality review toggle, announcement banner, plus API/SQLite/Azure AI Foundry connection diagnostics.

## Quick Start

### 1. Backend (`backend/`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add AZURE_AI_FOUNDRY_ENDPOINT, AZURE_AI_FOUNDRY_API_KEY, and AZURE_AI_DEFAULT_DEPLOYMENT to backend/.env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend (`frontend/`)
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open `http://127.0.0.1:5173`. The very first account created automatically becomes the platform **Admin**.

## Documentation
- [Architecture Overview](docs/ARCHITECTURE.md)
- [Backend Setup Guide](docs/BACKEND_SETUP.md)
- [Frontend Setup Guide](docs/FRONTEND_SETUP.md)
- [Azure AI Foundry Configuration Guide](docs/AZURE_FOUNDRY_GUIDE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Skill Generation Workflow](docs/SKILL_GENERATION_WORKFLOW.md)
