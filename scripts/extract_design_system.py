"""CLI entry point for design system extraction."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import httpx
from webatlas.browser import BrowserSession
from webatlas.design_system import extract_design_system
from webatlas.safety import USER_AGENT


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Extract design system tokens from a URL")
    parser.add_argument("url")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--out", default="design-system.json")
    args = parser.parse_args(argv)

    resp = httpx.get(args.url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=15.0)
    with BrowserSession(enabled=not args.no_browser) as browser:
        ds = extract_design_system([args.url], {args.url: resp.text}, browser=browser)

    Path(args.out).write_text(json.dumps(ds, indent=2), encoding="utf-8")
    print(f"Extracted design system ({ds.get('measurement_method')}) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
