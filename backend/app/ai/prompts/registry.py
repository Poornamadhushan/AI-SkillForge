"""File-backed prompt directory loader for versioned skill engineering prompts."""

from pathlib import Path
from typing import Dict, List

from pydantic import BaseModel

from app.core.exceptions import NotFoundException

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class PromptMetadata(BaseModel):
    """Public metadata for a registered prompt template."""

    name: str
    version: str
    description: str
    filename: str


class PromptTemplate(PromptMetadata):
    """Full prompt template including body content."""

    content: str


class PromptRegistry:
    """Loads markdown prompt templates from the prompt directory."""

    def __init__(self, templates_dir: Path = TEMPLATES_DIR) -> None:
        self._templates_dir = templates_dir
        self._cache: Dict[str, PromptTemplate] = {}
        self.reload()

    def reload(self) -> None:
        """Scan templates directory and parse header metadata."""
        self._cache.clear()
        if not self._templates_dir.exists():
            return

        for file_path in sorted(self._templates_dir.glob("*.md")):
            parsed = self._parse_template(file_path)
            self._cache[parsed.name] = parsed

    def _parse_template(self, file_path: Path) -> PromptTemplate:
        raw = file_path.read_text(encoding="utf-8")
        name = file_path.stem
        version = "1.0.0"
        description = "Registered prompt template"
        content = raw

        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) == 3:
                header_lines = parts[1].strip().splitlines()
                for line in header_lines:
                    if ":" in line:
                        key, val = line.split(":", 1)
                        key = key.strip().lower()
                        val = val.strip().strip('"').strip("'")
                        if key == "name" and val:
                            name = val
                        elif key == "version" and val:
                            version = val
                        elif key == "description" and val:
                            description = val
                content = parts[2].strip()

        return PromptTemplate(
            name=name,
            version=version,
            description=description,
            filename=file_path.name,
            content=content,
        )

    def list_prompts(self) -> List[PromptMetadata]:
        """Return metadata for all available prompts."""
        return [
            PromptMetadata(
                name=t.name,
                version=t.version,
                description=t.description,
                filename=t.filename,
            )
            for t in self._cache.values()
        ]

    def get_prompt(self, name: str) -> PromptTemplate:
        """Return a prompt template by name or raise NotFoundException."""
        if name not in self._cache:
            raise NotFoundException(
                f"Prompt template '{name}' was not found in the prompt directory.",
                details={"prompt_name": name},
            )
        return self._cache[name]
