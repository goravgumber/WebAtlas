"""CLI entry point to regenerate Markdown reports from an existing website-blueprint.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from webatlas.models import WebsiteBlueprint
from webatlas.reporting import generate_redesign_intelligence, write_output_bundle


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Regenerate WebAtlas report files from blueprint JSON")
    parser.add_argument("blueprint_json")
    parser.add_argument("--output-dir", default="webatlas-output")
    args = parser.parse_args(argv)

    raw = json.loads(Path(args.blueprint_json).read_text(encoding="utf-8"))
    bp = WebsiteBlueprint.model_validate(raw)
    bp.redesign_intelligence = generate_redesign_intelligence(bp)
    write_output_bundle(bp, Path(args.output_dir))
    print(f"Regenerated report bundle -> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
