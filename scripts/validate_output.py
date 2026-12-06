"""CLI entry point for validating WebAtlas output JSON files against JSON Schemas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from webatlas.validation import validate_output_directory


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Validate WebAtlas output directory")
    parser.add_argument("output_dir", default="webatlas-output", nargs="?")
    args = parser.parse_args(argv)

    report = validate_output_directory(Path(args.output_dir))
    if not report:
        print(f"No validatable JSON files found in {args.output_dir}")
        return 1

    has_errors = False
    for file_path, errs in report.items():
        if errs:
            has_errors = True
            print(f"FAIL {file_path}:")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"OK   {file_path}")
    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
