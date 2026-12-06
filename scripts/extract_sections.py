"""CLI entry point for single-page section extraction."""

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
from webatlas.safety import USER_AGENT
from webatlas.sections import extract_sections_from_html


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Extract ordered sections from a URL")
    parser.add_argument("url")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--out", default="sections.json")
    args = parser.parse_args(argv)

    html = ""
    rendered = False
    with BrowserSession(enabled=not args.no_browser) as browser:
        if browser.available:
            res = browser.fetch_rendered(args.url)
            if not res.error and res.html:
                html = res.html
                rendered = True
    if not html:
        resp = httpx.get(args.url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=15.0)
        html = resp.text

    sections = extract_sections_from_html(html, args.url, rendered_with_browser=rendered)
    Path(args.out).write_text(
        json.dumps([s.model_dump(mode="json") for s in sections], indent=2),
        encoding="utf-8",
    )
    print(f"Extracted {len(sections)} sections -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
