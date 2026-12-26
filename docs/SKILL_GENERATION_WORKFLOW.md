# Skill Generation Workflow

1. **User Input (`frontend`)**: In **Skill Workspace → Generate New Skill**, the user enters required fields (*Skill Name*, *Domain/Category*, *Objective*, *Detailed Description*) and optional engineering constraints (*Target Environment*, *Capabilities*, *Inputs*, *Outputs*, *Constraints*, *Security Requirements*, *Instructions Style*).
2. **API Request (`POST /api/v1/skills/generate`)**: FastAPI validates the request via `SkillGenerateRequest` and delegates to `SkillService.generate_skill`.
3. **Prompt Rendering (`SkillGeneratorEngine`)**: Renders `skill_blueprint` v2.0.0 (`app/ai/prompts/templates/skill_blueprint.md`) and enforces `AI_MAX_PROMPT_CHARS`.
4. **Azure AI Foundry Inference (`AzureFoundryClient`)**: Calls `AsyncChatCompletionsClient.complete(...)` with `response_format="json_object"`, configured timeout, and bounded retries.
5. **Token Accounting (`TokenUsageTracker`)**: Records only actual usage returned by the model response into `token_usage` (never fabricates counts).
6. **Structured Validation (`GeneratedSkillOutput`)**:
   - Extracts JSON safely.
   - Verifies `SKILL.md` (with YAML `name:`/`description:` frontmatter and required sections) and `README.md`.
   - Rejects unsafe or traversal file paths (`..`, absolute paths, unsupported directories).
7. **Persistence & Preview**: Saves the complete package to SQLite (`skills` table) when `save=true`, displays the file tree + GFM Markdown preview in the UI, and supports ZIP download via `GET /api/v1/skills/{skill_id}/export`.
