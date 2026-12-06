"""CLI entry point for WebAtlas Route Discovery."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from webatlas.browser import BrowserSession
from webatlas.discovery import discover_routes
from webatlas.models import CrawlConfig, ExecutionMode


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Discover routes for a target URL")
    parser.add_argument("url")
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--out", default="routes.json")
    args = parser.parse_args(argv)

    cfg = CrawlConfig(
        target_url=args.url,
        mode=ExecutionMode.QUICK,
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        use_browser=not args.no_browser,
    )
    with BrowserSession(enabled=cfg.use_browser) as browser:
        res = discover_routes(cfg, browser=browser)

    Path(args.out).write_text(
        json.dumps([r.model_dump(mode="json") for r in res.routes], indent=2),
        encoding="utf-8",
    )
    print(f"Discovered {len(res.routes)} routes -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
