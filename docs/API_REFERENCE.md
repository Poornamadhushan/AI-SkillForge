# AI SkillForge — API v1 Reference

Base URL: `http://127.0.0.1:8000/api/v1`

## Public & Authentication (`/auth`, `/templates`)

- `GET /api/v1/auth/config` — Public sign-up status (`signups_enabled`, `first_user_setup`).
- `POST /api/v1/auth/register` — Register a user account (first user becomes `admin`; blocked with `403` when admin disables open sign-ups).
- `POST /api/v1/auth/login` — Authenticate and receive a Bearer JWT.
- `GET /api/v1/auth/me` — Return authenticated user profile.
- `GET /api/v1/templates` — List active starter templates shown to users.

## End-User Workspace (`/workspace`, `/skills`)

- `GET /api/v1/workspace/quota` — User's daily generation counter (`daily_limit`, `used_today`, `remaining`, `generation_available`, `announcement`).
- `POST /api/v1/skills/generate` — Generate a validated Agent Skill package via Azure AI Foundry.
- `GET /api/v1/skills?scope=mine` — List the current user's saved skills.
- `POST /api/v1/skills` — Save a manual skill draft or generated package.
- `GET /api/v1/skills/{skill_id}` — Retrieve a skill package and its files.
- `PUT /api/v1/skills/{skill_id}` — Save inline edits to metadata or files.
- `POST /api/v1/skills/{skill_id}/evaluate` (and `POST /api/v1/skills/evaluate`) — Run structural quality check + optional AI suggestions.
- `DELETE /api/v1/skills/{skill_id}` — Delete a saved skill.
- `GET /api/v1/skills/{skill_id}/export` — Download `<slug>.zip` archive.

## Admin Console (`/admin`, `/system`, `/ai`, Admin only)

- `GET /api/v1/admin/overview` — Total users, skills, generations today, failures today, and 30d token/cost KPIs.
- `GET /api/v1/admin/analytics?days=14` — Daily time-series and per-user token & estimated cost breakdown.
- `GET /api/v1/admin/users` — All users with skill counts, today's usage, and effective daily limit.
- `PATCH /api/v1/admin/users/{user_id}` — Update role (`user`/`admin`), `is_active`, or custom `daily_limit` (`use_default_daily_limit: true` resets).
- `GET /api/v1/admin/skills` / `DELETE /api/v1/admin/skills/{skill_id}` — Inspect and moderate any user's skills.
- `GET|POST /api/v1/admin/templates`, `PUT|DELETE /api/v1/admin/templates/{template_id}` — Manage starter templates.
- `GET|PUT /api/v1/admin/settings` — Read/update live platform settings (`signups_enabled`, `default_daily_generation_limit`, `max_completion_tokens`, `ai_review_enabled`, `announcement`).
- `GET /api/v1/admin/logs?status=all|success|failed` — Troubleshooting logs with latency, tokens, and `error_code`/`error_message`.
- `GET /api/v1/system/status` & `GET /api/v1/health` — Infrastructure, SQLite/Cosmos, and Azure AI Foundry health diagnostics.
