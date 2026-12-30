# AI SkillForge — API v1 Reference

Base URL: `http://127.0.0.1:8000/api/v1`

## Health & Container Probes

- `GET /health` & `GET /api/v1/health` — Overall API, storage, and AI integration health (sanitized in `APP_ENV=production`).
- `GET /health/live` & `GET /api/v1/health/live` — Lightweight container liveness probe.
- `GET /health/ready` & `GET /api/v1/health/ready` — Readiness probe (returns `503` if storage is disconnected).

## Authentication, Sessions & Personal API Keys (`/auth`)

- `GET /api/v1/auth/config` — Public sign-up status, initial admin setup flag, and social OAuth provider availability.
- `POST /api/v1/auth/register` — Register a user account (rate-limited; enforces password complexity and `ADMIN_BOOTSTRAP_EMAILS`).
- `POST /api/v1/auth/login` — Authenticate with brute-force protection and receive a Bearer JWT.
- `GET /api/v1/auth/oauth/{provider}/authorize` & `GET /api/v1/auth/oauth/{provider}/callback` — Google, GitHub, and LinkedIn OAuth 2.0 / OIDC login.
- `POST /api/v1/auth/oauth/exchange` — Exchange a 90-second one-time OAuth ticket for a session JWT (replay-protected).
- `GET /api/v1/auth/me` — Return authenticated user profile (supports JWT or `X-API-Key` / `Bearer skf_...`).
- `PATCH /api/v1/auth/me` — Update display name or avatar URL.
- `POST /api/v1/auth/change-password` — Change password (or set initial password for OAuth-only users) and invalidate prior sessions.
- `POST /api/v1/auth/logout` — Revoke the active JWT immediately.
- `POST /api/v1/auth/revoke-sessions` — Increment `token_version` to sign out all other devices and return a fresh JWT.
- `POST /api/v1/auth/refresh` — Rotate the current JWT for a fresh access token.
- `GET|POST /api/v1/auth/api-keys` & `DELETE /api/v1/auth/api-keys/{key_id}` — Manage scoped Personal API Keys (`skills:read`, `skills:write`, `skills:generate`).

## End-User Workspace (`/workspace`, `/skills`, `/templates`)

- `GET /api/v1/templates` — List active starter templates.
- `GET /api/v1/workspace/quota` — User's daily generation allowance (`daily_limit`, `used_today`, `remaining`, `generation_available`, `announcement`).
- `POST /api/v1/skills/generate` — Generate a validated Agent Skill package via Azure AI Foundry.
- `POST /api/v1/skills/import` — Safely import and validate a skill package ZIP (base64 JSON or raw `application/zip`).
- `GET /api/v1/skills?scope=mine` — List the current user's saved skills.
- `POST /api/v1/skills` — Save a manual skill draft or generated package.
- `GET /api/v1/skills/{skill_id}` — Retrieve a skill package and its files.
- `PUT /api/v1/skills/{skill_id}` — Save inline edits to metadata or files.
- `POST /api/v1/skills/{skill_id}/duplicate` — Clone an existing skill package into a new editable draft.
- `POST /api/v1/skills/{skill_id}/evaluate` & `POST /api/v1/skills/evaluate` — Run deterministic quality/security lint + optional rate-limited AI rubric review.
- `DELETE /api/v1/skills/{skill_id}` — Delete a saved skill.
- `GET /api/v1/skills/{skill_id}/export` — Download `<slug>.zip` archive.

## Admin Console (`/admin`, `/system`, `/ai`, Admin Interactive JWT Only)

- `GET /api/v1/admin/readiness` — Live production readiness and security posture report.
- `GET /api/v1/admin/audit-logs` — Immutable security and administrative governance audit trail.
- `GET /api/v1/admin/overview` — Headline platform KPIs and 30d token/cost metrics.
- `GET /api/v1/admin/analytics?days=14` — Daily time-series and per-user token & estimated cost breakdown.
- `GET /api/v1/admin/users` & `PATCH /api/v1/admin/users/{user_id}` — User roles, suspension, and custom daily limits.
- `GET /api/v1/admin/skills` & `DELETE /api/v1/admin/skills/{skill_id}` — Cross-platform skill moderation.
- `GET|POST /api/v1/admin/templates` & `PUT|DELETE /api/v1/admin/templates/{template_id}` — Manage starter templates.
- `GET|PUT /api/v1/admin/settings` — Live platform controls (`signups_enabled`, `default_daily_generation_limit`, `max_completion_tokens`, `ai_review_enabled`, `announcement`).
- `GET /api/v1/admin/logs` & `GET /api/v1/admin/limits` — AI request troubleshooting logs and active rate-limit guardrails.
- `GET /api/v1/system/status` — Infrastructure, storage, prompt registry, and Azure AI Foundry diagnostics.
