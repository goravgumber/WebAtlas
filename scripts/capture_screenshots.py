"""CLI entry point for multi-viewport responsive audit & screenshot capture."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from webatlas.browser import BrowserSession
from webatlas.models import DEFAULT_VIEWPORTS
from webatlas.responsive import audit_page_viewports


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Capture responsive screenshots and layout metrics")
    parser.add_argument("url")
    parser.add_argument("--output-dir", default="webatlas-output")
    args = parser.parse_args(argv)

    out_dir = Path(args.output_dir)
    with BrowserSession(enabled=True) as browser:
        res = audit_page_viewports(args.url, DEFAULT_VIEWPORTS, out_dir, browser=browser)

    print(json.dumps({k: v.model_dump(mode="json") for k, v in res.items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
