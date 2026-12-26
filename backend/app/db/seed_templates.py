"""Default starter templates seeded on first database initialization."""

from typing import Any, Dict, List

DEFAULT_STARTER_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "tpl_code_reviewer",
        "title": "Code Reviewer",
        "category": "engineering",
        "icon": "code",
        "summary": "Reviews pull requests for bugs, edge cases, readability, and maintainability.",
        "objective": "Perform thorough, constructive code reviews that catch logic bugs, security flaws, and maintainability issues before merge.",
        "description": (
            "Create a skill that inspects changed source files or diffs, identifies correctness bugs, "
            "race conditions, missing validation, and unclear naming, and outputs prioritized review feedback "
            "ordered by severity (Critical, Warning, Suggestion) with concrete code fixes."
        ),
        "target_environment": "Coding Assistant / IDE Agent",
        "capabilities": ["diff analysis", "bug detection", "refactoring suggestions"],
        "input_requirements": "Git diff, pull request files, or target source files.",
        "expected_output_format": "Structured Markdown review grouped by Critical, Warning, and Nit with file/line citations.",
        "constraints": "Do not invent issues without citing exact lines; preserve existing project conventions.",
        "security_requirements": "Never echo secrets found in code; flag hardcoded credentials immediately.",
        "instructions_style": "step_by_step",
        "is_active": True,
        "sort_order": 10,
    },
    {
        "id": "tpl_api_doc_writer",
        "title": "API Doc Writer",
        "category": "documentation",
        "icon": "book",
        "summary": "Turns backend routes and schemas into clear developer API documentation with examples.",
        "objective": "Generate accurate, copy-paste-ready API reference documentation directly from route handlers and schemas.",
        "description": (
            "Create a skill that reads REST or GraphQL endpoint definitions and request/response models, "
            "then produces developer-friendly Markdown documentation complete with authentication headers, "
            "parameter tables, realistic curl/HTTP examples, and error response codes."
        ),
        "target_environment": "Documentation & Developer Agent",
        "capabilities": ["route inspection", "schema extraction", "example generation"],
        "input_requirements": "Source files containing API routes, controllers, or OpenAPI schemas.",
        "expected_output_format": "Clean Markdown API reference with endpoint tables, JSON payloads, and status codes.",
        "constraints": "Document only fields and status codes actually implemented in the code.",
        "security_requirements": "Use placeholder tokens (e.g., <YOUR_API_TOKEN>) in all examples.",
        "instructions_style": "step_by_step",
        "is_active": True,
        "sort_order": 20,
    },
    {
        "id": "tpl_unit_test_architect",
        "title": "Unit Test Generator",
        "category": "testing",
        "icon": "flask",
        "summary": "Designs deterministic unit and edge-case tests matching your project's test runner.",
        "objective": "Write high-value unit tests covering happy paths, boundary conditions, and failure modes.",
        "description": (
            "Create a skill that analyzes a target module or function, detects the project's existing test framework "
            "(pytest, Vitest, Jest, JUnit), mocks external I/O cleanly, and produces runnable unit tests covering "
            "normal behavior, boundary inputs, and error handling."
        ),
        "target_environment": "Coding Assistant / CI Agent",
        "capabilities": ["test case design", "mocking external dependencies", "assertion verification"],
        "input_requirements": "Target function/module path and existing test suite configuration.",
        "expected_output_format": "Complete test file ready to run with clear test names and arrange-act-assert structure.",
        "constraints": "Avoid brittle snapshot assertions or live external network calls in unit tests.",
        "security_requirements": "Never use real production endpoints or credentials in test fixtures.",
        "instructions_style": "step_by_step",
        "is_active": True,
        "sort_order": 30,
    },
    {
        "id": "tpl_security_auditor",
        "title": "Security Auditor",
        "category": "security",
        "icon": "shield",
        "summary": "Audits web endpoints, auth checks, and file/SQL operations against OWASP risks.",
        "objective": "Identify authentication, authorization, injection, and secret-exposure vulnerabilities.",
        "description": (
            "Create a skill that performs a read-only security review of backend and frontend code, checking for "
            "broken access control, injection flaws, path traversal, insecure defaults, and leaked secrets, and "
            "produces actionable remediation steps."
        ),
        "target_environment": "Security Review Agent",
        "capabilities": ["OWASP audit", "access-control check", "remediation guidance"],
        "input_requirements": "Application source directory or specific authentication/API modules.",
        "expected_output_format": "Prioritized security report with severity, affected file/line, exploit scenario, and fix.",
        "constraints": "Read-only analysis only; do not run destructive exploit payloads.",
        "security_requirements": "Redact any discovered secrets in the output report.",
        "instructions_style": "strict_spec",
        "is_active": True,
        "sort_order": 40,
    },
    {
        "id": "tpl_sql_migration_helper",
        "title": "Database & SQL Designer",
        "category": "data",
        "icon": "database",
        "summary": "Designs normalized schemas, indexes, and zero-downtime migration scripts.",
        "objective": "Produce safe, performant SQL schemas, queries, and reversible database migrations.",
        "description": (
            "Create a skill that helps design relational tables, indexes, and migrations, flags full-table locks "
            "or N+1 query patterns, and includes both forward migration and rollback verification steps."
        ),
        "target_environment": "Data & Backend Agent",
        "capabilities": ["schema modeling", "query optimization", "safe migrations"],
        "input_requirements": "Current schema/ORM models and desired data model changes.",
        "expected_output_format": "SQL or migration script paired with index rationale and rollback plan.",
        "constraints": "Ensure backward compatibility and explicit rollback steps for destructive changes.",
        "security_requirements": "Enforce parameterized queries and least-privilege access.",
        "instructions_style": "strict_spec",
        "is_active": True,
        "sort_order": 50,
    },
    {
        "id": "tpl_release_notes",
        "title": "Release Notes Writer",
        "category": "devops",
        "icon": "rocket",
        "summary": "Transforms commit history and PRs into clear customer-ready release notes.",
        "objective": "Summarize technical commits into clear user-facing release notes and upgrade instructions.",
        "description": (
            "Create a skill that groups commits or pull requests into New Features, Improvements, Bug Fixes, and "
            "Breaking Changes, translating internal implementation details into clear benefits and action items for users."
        ),
        "target_environment": "Release & Product Agent",
        "capabilities": ["changelog synthesis", "breaking-change detection", "user communication"],
        "input_requirements": "Git log, PR titles/descriptions, or milestone notes.",
        "expected_output_format": "Polished Markdown release notes with categorized highlights and upgrade checklist.",
        "constraints": "Do not invent features not present in the commit list.",
        "security_requirements": "Omit internal infrastructure hostnames, private URLs, or sensitive incident details.",
        "instructions_style": "concise",
        "is_active": True,
        "sort_order": 60,
    },
]
