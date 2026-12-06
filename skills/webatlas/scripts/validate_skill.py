#!/usr/bin/env python3
"""Structural validation for the canonical WebAtlas Agent Skill package."""

from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL_MD = SKILL_DIR / "SKILL.md"
REQUIRED_HEADINGS = (
    "## Interactive Invocation Workflow",
    "## Execution Workflow",
    "## Execution Modes",
    "## Core Safety & Evidence Rules",
)


def validate_skill_package(skill_dir: Path = SKILL_DIR) -> list[str]:
    """Return a list of structural validation errors for skills/webatlas/."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"Missing {skill_md}"]

    content = skill_md.read_text(encoding="utf-8")
    if not content.startswith("---\n"):
        errors.append("SKILL.md must begin with YAML frontmatter (---)")
    else:
        parts = content.split("---", 2)
        frontmatter = parts[1] if len(parts) == 3 else ""
        name = re.search(r"^name:\s*(\S+)\s*$", frontmatter, re.MULTILINE)
        description = re.search(r"^description:\s*(.+)$", frontmatter, re.MULTILINE)
        if not name or name.group(1) != "webatlas":
            errors.append("Frontmatter 'name' must be 'webatlas'")
        if not description or not 1 <= len(description.group(1).strip()) <= 1024:
            errors.append("Frontmatter 'description' must be 1-1024 characters")

    for heading in REQUIRED_HEADINGS:
        if heading not in content:
            errors.append(f"Missing required section: {heading}")

    # Verify all relative references/ and scripts/ links in SKILL.md exist inside skill_dir
    for rel in re.findall(r"(?:references|scripts)/[a-zA-Z0-9_.-]+", content):
        if not (skill_dir / rel).is_file():
            errors.append(f"Broken relative skill reference: {rel}")

    return errors


def main() -> int:
    errors = validate_skill_package()
    if errors:
        print("WebAtlas skill validation failed:", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 1
    print("WebAtlas skill package is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
