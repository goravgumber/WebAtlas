"""CLI entry point for safe interactive functionality analysis."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import httpx
from webatlas.browser import BrowserSession
from webatlas.interactions import analyze_page_interactions
from webatlas.safety import USER_AGENT


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Analyze interactive elements safely")
    parser.add_argument("url")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--out", default="interactions.json")
    args = parser.parse_args(argv)

    resp = httpx.get(args.url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=15.0)
    route = urlparse(args.url).path or "/"
    with BrowserSession(enabled=not args.no_browser) as browser:
        records = analyze_page_interactions(args.url, route, resp.text, browser=browser)

    Path(args.out).write_text(
        json.dumps([r.model_dump(mode="json") for r in records], indent=2),
        encoding="utf-8",
    )
    print(f"Recorded {len(records)} interactions -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
