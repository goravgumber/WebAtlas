"""Tests for the canonical portable skills/webatlas package."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from fixture_server import FixtureServer

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "webatlas"


def test_canonical_skill_structure_and_no_duplicates():
    assert (SKILL_DIR / "SKILL.md").is_file()
    assert (SKILL_DIR / "scripts" / "run_webatlas.py").is_file()
    assert (SKILL_DIR / "scripts" / "validate_skill.py").is_file()
    assert not (REPO_ROOT / "SKILL.md").exists(), "Duplicate root SKILL.md should not exist"
    assert not (REPO_ROOT / "references").exists(), "Duplicate root references/ should not exist"

    res = subprocess.run(
        [sys.executable, str(SKILL_DIR / "scripts" / "validate_skill.py")],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "valid" in res.stdout.lower()


def test_portable_skill_runs_from_copied_directory_outside_repo(tmp_path):
    copied_skill = tmp_path / "installed_skills" / "webatlas"
    shutil.copytree(SKILL_DIR, copied_skill)

    work_dir = tmp_path / "user_workspace"
    work_dir.mkdir()
    out_dir = work_dir / "webatlas-output"

    env = {"PYTHONPATH": str(REPO_ROOT / "src")}
    import os

    full_env = {**os.environ, **env}

    with FixtureServer() as srv:
        res = subprocess.run(
            [
                sys.executable,
                str(copied_skill / "scripts" / "run_webatlas.py"),
                srv.base_url,
                "--mode",
                "quick",
                "--max-pages",
                "3",
                "--no-browser",
                "--rate-limit",
                "0",
                "--output-dir",
                str(out_dir),
            ],
            cwd=str(work_dir),
            env=full_env,
            capture_output=True,
            text=True,
            check=True,
        )
    assert "Schema validation: OK" in res.stdout
    assert (out_dir / "website-blueprint.json").is_file()
    assert (out_dir / "overview.md").is_file()
