#!/usr/bin/env python3
"""Portable WebAtlas skill runner — works from any working directory."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path


def _bootstrap_webatlas() -> None:
    """Ensure the webatlas package is importable regardless of current working directory."""
    try:
        import webatlas  # noqa: F401
        return
    except ImportError:
        pass

    # Fallback when skills/webatlas is linked/running inside the WebAtlas repository
    repo_src = Path(__file__).resolve().parents[3] / "src"
    if repo_src.is_dir() and str(repo_src) not in sys.path:
        sys.path.insert(0, str(repo_src))
        try:
            import webatlas  # noqa: F401
            return
        except ImportError:
            pass

    print(
        "Error: The 'webatlas' Python package is not installed in the active Python environment.\n"
        "Install it from the WebAtlas repository root with:\n"
        "  pip install -e .\n"
        "  python -m playwright install chromium",
        file=sys.stderr,
    )
    raise SystemExit(2)


def _check_dependencies() -> list[str]:
    missing: list[str] = []
    for mod in ("httpx", "bs4", "pydantic", "jsonschema"):
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    return missing


def _check_playwright_chromium() -> tuple[bool, str | None]:
    try:
        from playwright.sync_api import sync_playwright
        from webatlas.browser import resolve_playwright_browsers_path

        resolve_playwright_browsers_path()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            browser.close()
        return True, None
    except Exception as exc:
        return False, str(exc)


def main(argv: list[str] | None = None) -> int:
    _bootstrap_webatlas()

    missing = _check_dependencies()
    if missing:
        print(
            f"Error: Missing required Python dependencies: {', '.join(missing)}\n"
            "Install them from the WebAtlas repository with: pip install -e .",
            file=sys.stderr,
        )
        return 2

    from webatlas.cli import build_parser, run_webatlas
    from webatlas.models import CrawlConfig, ExecutionMode
    from webatlas.validation import validate_output_directory

    parser = build_parser()
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Verify Python dependencies and Playwright Chromium without crawling",
    )
    args = parser.parse_args(argv)

    chromium_ok, chromium_err = _check_playwright_chromium()
    if args.check_only:
        print(f"Dependencies: OK | Playwright Chromium: {'OK' if chromium_ok else f'UNAVAILABLE ({chromium_err})'}")
        return 0 if chromium_ok else 1

    if (not args.no_browser) and not chromium_ok:
        print(
            "Error: Playwright Chromium is unavailable, so browser-based analysis cannot run.\n"
            f"Details: {chromium_err}\n"
            "Install Chromium with:\n"
            "  python -m playwright install chromium\n"
            "Or pass '--no-browser' to run explicitly in static HTTP/HTML mode.",
            file=sys.stderr,
        )
        return 2

    use_browser = not args.no_browser

    config = CrawlConfig(
        target_url=args.url,
        mode=ExecutionMode(args.mode),
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        allowed_domains=args.allowed_domain,
        excluded_patterns=args.exclude_pattern,
        allowed_patterns=args.allow_pattern,
        output_dir=args.output_dir,
        use_browser=use_browser,
        capture_screenshots=(not args.no_screenshots) and use_browser,
        respect_robots_txt=not args.ignore_robots,
        compare_target=args.compare_target,
        rate_limit_seconds=args.rate_limit,
        request_timeout=args.timeout,
    )

    bp = run_webatlas(config)
    out_dir = Path(config.output_dir).resolve()

    report = validate_output_directory(out_dir)
    schema_errors = {k: v for k, v in report.items() if v}

    print(
        f"WebAtlas complete ({bp.mode.value}): "
        f"{bp.coverage.discovered_urls} routes, "
        f"{bp.coverage.analyzed_pages} pages analyzed, "
        f"{bp.coverage.failed_pages} broken, "
        f"{bp.coverage.inaccessible_routes} inaccessible -> {out_dir}"
    )

    if schema_errors:
        print("Schema validation errors detected:", file=sys.stderr)
        for path, errs in schema_errors.items():
            print(f"  {path}: {errs}", file=sys.stderr)
        return 1

    print(f"Schema validation: OK ({len(report)} file(s) validated)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
