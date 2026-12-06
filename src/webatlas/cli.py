"""Main orchestration and CLI for WebAtlas."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from webatlas.browser import BrowserSession
from webatlas.design_system import extract_design_system
from webatlas.discovery import discover_routes
from webatlas.interactions import analyze_page_interactions
from webatlas.models import (
    AnalysisStatus,
    CoverageReport,
    CrawlConfig,
    DiscoveryStatus,
    ExecutionMode,
    InteractionRecord,
    PageRecord,
    ViewportSpec,
    WebsiteBlueprint,
)
from webatlas.reporting import (
    compare_blueprints,
    generate_redesign_intelligence,
    write_output_bundle,
)
from webatlas.responsive import audit_page_viewports
from webatlas.sections import extract_sections_from_html
from webatlas.seo_nav import (
    build_component_inventory,
    build_navigation_map,
    classify_page_type,
    extract_seo_metadata,
)
from webatlas.url_utils import normalize_url


def run_webatlas(config: CrawlConfig) -> WebsiteBlueprint:
    """Execute a WebAtlas reconnaissance run according to the configured mode."""
    out_dir = Path(config.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Single-page mode bounds crawl to 1 page at depth 0
    if config.mode == ExecutionMode.PAGE:
        config.max_depth = 0
        config.max_pages = 1

    with BrowserSession(
        enabled=config.use_browser,
        timeout_ms=int(config.request_timeout * 1000),
    ) as browser:
        discovery = discover_routes(config, browser=browser)
        limitations = list(discovery.limitations)
        if config.use_browser and not browser.available and browser.unavailable_reason:
            limitations.append(
                f"Fallback to static HTTP/HTML mode: {browser.unavailable_reason}"
            )

        # Determine which routes to inspect as pages
        inspectable_routes = [
            r
            for r in discovery.routes
            if r.discovery_status
            in (
                DiscoveryStatus.CONFIRMED,
                DiscoveryStatus.ORPHAN,
                DiscoveryStatus.REDIRECTED,
            )
            and (r.http_status is None or r.http_status < 400)
        ]

        pages: list[PageRecord] = []
        pages_html: dict[str, str] = {}
        all_interactions: list[InteractionRecord] = []
        viewports_inspected: set[str] = set()
        viewport_failures: list[str] = []

        do_sections = config.mode in (
            ExecutionMode.DEEP,
            ExecutionMode.PAGE,
            ExecutionMode.DESIGN,
            ExecutionMode.FUNCTIONAL,
            ExecutionMode.REDESIGN,
            ExecutionMode.COMPARE,
        )
        do_interactions = config.mode in (
            ExecutionMode.FUNCTIONAL,
            ExecutionMode.REDESIGN,
            ExecutionMode.PAGE,
            ExecutionMode.COMPARE,
        )
        do_viewports = config.capture_screenshots and config.mode in (
            ExecutionMode.DEEP,
            ExecutionMode.PAGE,
            ExecutionMode.DESIGN,
            ExecutionMode.REDESIGN,
            ExecutionMode.COMPARE,
        )

        for route in inspectable_routes:
            fetched = discovery.pages_cache.get(route.url) or discovery.pages_cache.get(
                route.redirect_target or ""
            )
            if fetched is None or not fetched.html:
                pages.append(
                    PageRecord(
                        id=route.id.replace("route-", "page-", 1),
                        route=route.normalized_path,
                        url=route.url,
                        page_type="other",
                        title=route.title,
                        discovery_status=route.discovery_status.value,
                        analysis_status=AnalysisStatus.SKIPPED,
                        http_status=route.http_status,
                        errors=["No HTML content cached for route"],
                    )
                )
                continue

            pages_html[route.url] = fetched.html
            seo = extract_seo_metadata(
                fetched.html, fetched.final_url, config.allowed_domains
            )
            page_type = classify_page_type(route.url, fetched.html, seo.title)
            route.page_type = page_type

            vp_results = {}
            if do_viewports:
                vp_results = audit_page_viewports(
                    route.url,
                    config.viewports,
                    out_dir,
                    browser=browser,
                    capture_screenshots=config.capture_screenshots,
                    extra_headers=config.auth_headers,
                )
                for vp_name, vp_res in vp_results.items():
                    if vp_res.status == "passed":
                        viewports_inspected.add(vp_name)
                    elif vp_res.status == "failed":
                        viewport_failures.append(f"{route.normalized_path}:{vp_name} ({vp_res.error})")

            desktop_shot = (
                vp_results["desktop"].screenshot_path
                if "desktop" in vp_results and vp_results["desktop"].screenshot_path
                else None
            )

            sections = (
                extract_sections_from_html(
                    fetched.html,
                    route.url,
                    rendered_with_browser=fetched.rendered_with_browser,
                    screenshot_ref=desktop_shot,
                )
                if do_sections
                else []
            )

            shared = []
            for s in sections:
                if s.section_type == "header":
                    shared.append("MainHeader")
                elif s.section_type == "footer":
                    shared.append("MainFooter")

            if do_interactions:
                ints = analyze_page_interactions(
                    route.url,
                    route.normalized_path,
                    fetched.html,
                    browser=browser,
                    extra_headers=config.auth_headers,
                )
                all_interactions.extend(ints)

            status = AnalysisStatus.COMPLETE
            if do_viewports and any(v.status == "failed" for v in vp_results.values()):
                status = AnalysisStatus.PARTIAL

            pages.append(
                PageRecord(
                    id=route.id.replace("route-", "page-", 1),
                    route=route.normalized_path,
                    url=route.url,
                    page_type=page_type,
                    title=seo.title or route.title,
                    discovery_status=route.discovery_status.value,
                    analysis_status=status,
                    http_status=fetched.status_code,
                    rendered_with_browser=fetched.rendered_with_browser,
                    sections=sections,
                    shared_components=list(dict.fromkeys(shared)),
                    seo=seo,
                    viewports=vp_results,
                )
            )

        nav_map = build_navigation_map(
            discovery.routes,
            pages_html,
            config.target_url,
            discovery.inbound_links,
            discovery.outbound_links,
        )
        comp_inv = build_component_inventory(pages) if do_sections else {"components": []}

        design_sys = (
            extract_design_system(
                [p.url for p in pages],
                pages_html,
                browser=browser,
                extra_headers=config.auth_headers,
            )
            if config.mode
            in (ExecutionMode.DESIGN, ExecutionMode.REDESIGN, ExecutionMode.PAGE, ExecutionMode.COMPARE)
            else {}
        )

        failed_routes = sum(
            1
            for r in discovery.routes
            if r.discovery_status == DiscoveryStatus.BROKEN
        )
        inaccessible_routes = sum(
            1
            for r in discovery.routes
            if r.discovery_status == DiscoveryStatus.INACCESSIBLE
        )
        redirects = sum(
            1
            for r in discovery.routes
            if r.discovery_status == DiscoveryStatus.REDIRECTED
        )
        duplicates = sum(
            1
            for r in discovery.routes
            if r.discovery_status in (DiscoveryStatus.DUPLICATE, DiscoveryStatus.QUERY_VARIATION)
        )
        incomplete_pages = sum(
            1 for p in pages if p.analysis_status != AnalysisStatus.COMPLETE
        )
        skipped_pages = sum(
            1 for p in pages if p.analysis_status == AnalysisStatus.SKIPPED
        )

        coverage = CoverageReport(
            discovered_urls=len(discovery.routes),
            analyzed_pages=sum(
                1 for p in pages if p.analysis_status in (AnalysisStatus.COMPLETE, AnalysisStatus.PARTIAL)
            ),
            failed_pages=failed_routes,
            skipped_pages=skipped_pages,
            redirects=redirects,
            duplicates=duplicates,
            inaccessible_routes=inaccessible_routes,
            incomplete_pages=incomplete_pages,
            viewports_inspected=sorted(viewports_inspected),
            viewport_failures=viewport_failures,
        )

        blueprint = WebsiteBlueprint(
            target_url=normalize_url(config.target_url),
            mode=config.mode,
            browser_available=browser.available,
            coverage=coverage,
            routes=discovery.routes,
            pages=pages,
            navigation_map=nav_map,
            component_inventory=comp_inv,
            design_system=design_sys,
            interactions=all_interactions,
            limitations=limitations,
        )
        blueprint.redesign_intelligence = generate_redesign_intelligence(blueprint)

        write_output_bundle(blueprint, out_dir, external_links=discovery.external_links)

        if config.mode == ExecutionMode.COMPARE and config.compare_target:
            comp_config = config.model_copy(
                update={
                    "target_url": config.compare_target,
                    "mode": ExecutionMode.DEEP,
                    "output_dir": str(out_dir / "compare-target"),
                    "compare_target": None,
                }
            )
            redesigned_bp = run_webatlas(comp_config)
            diff = compare_blueprints(blueprint, redesigned_bp)
            (out_dir / "compare-diff.json").write_text(
                json.dumps(diff, indent=2), encoding="utf-8"
            )

        return blueprint


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="webatlas",
        description="WebAtlas — Website Intelligence & Redesign Discovery Skill",
    )
    parser.add_argument("url", help="Target website URL to inspect")
    parser.add_argument(
        "--mode",
        choices=[m.value for m in ExecutionMode],
        default=ExecutionMode.REDESIGN.value,
        help="Execution mode (default: redesign)",
    )
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--output-dir", default="webatlas-output")
    parser.add_argument("--allowed-domain", action="append", default=[])
    parser.add_argument("--exclude-pattern", action="append", default=[])
    parser.add_argument("--allow-pattern", action="append", default=[])
    parser.add_argument("--no-browser", action="store_true", help="Disable Playwright browser")
    parser.add_argument("--no-screenshots", action="store_true", help="Skip viewport screenshots")
    parser.add_argument("--ignore-robots", action="store_true", help="Ignore robots.txt")
    parser.add_argument("--compare-target", default=None, help="Second URL for compare mode")
    parser.add_argument("--rate-limit", type=float, default=0.25)
    parser.add_argument("--timeout", type=float, default=15.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = CrawlConfig(
        target_url=args.url,
        mode=ExecutionMode(args.mode),
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        allowed_domains=args.allowed_domain,
        excluded_patterns=args.exclude_pattern,
        allowed_patterns=args.allow_pattern,
        output_dir=args.output_dir,
        use_browser=not args.no_browser,
        capture_screenshots=not args.no_screenshots,
        respect_robots_txt=not args.ignore_robots,
        compare_target=args.compare_target,
        rate_limit_seconds=args.rate_limit,
        request_timeout=args.timeout,
    )
    bp = run_webatlas(config)
    print(
        f"WebAtlas complete ({bp.mode.value}): "
        f"{bp.coverage.discovered_urls} routes, "
        f"{bp.coverage.analyzed_pages} pages analyzed -> {config.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
