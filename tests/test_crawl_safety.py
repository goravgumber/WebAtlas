"""Tests for crawl safety: limits, robots.txt, header redaction, and unavailable sites."""

from fixture_server import FixtureServer
from webatlas.cli import run_webatlas
from webatlas.discovery import discover_routes
from webatlas.models import CrawlConfig, DiscoveryStatus, ExecutionMode
from webatlas.safety import sanitize_headers


def test_max_pages_limit_and_robots(tmp_path):
    with FixtureServer() as srv:
        cfg = CrawlConfig(
            target_url=srv.base_url,
            mode=ExecutionMode.QUICK,
            max_pages=2,
            max_depth=3,
            rate_limit_seconds=0.0,
            use_browser=False,
            output_dir=str(tmp_path / "limited"),
        )
        res = discover_routes(cfg, browser=None)
        assert any("max_pages=2" in lim for lim in res.limitations)


def test_robots_disallow_respected():
    with FixtureServer() as srv:
        cfg = CrawlConfig(
            target_url=f"{srv.base_url}/disallowed",
            mode=ExecutionMode.QUICK,
            max_pages=5,
            rate_limit_seconds=0.0,
            use_browser=False,
        )
        res = discover_routes(cfg, browser=None)
        by_path = {r.normalized_path: r for r in res.routes}
        assert by_path["/disallowed"].discovery_status == DiscoveryStatus.INACCESSIBLE


def test_sensitive_headers_redacted():
    cleaned = sanitize_headers({"Authorization": "Bearer secret", "Accept": "text/html"})
    assert cleaned["Authorization"] == "[REDACTED]"
    assert cleaned["Accept"] == "text/html"


def test_unavailable_website_handled_gracefully(tmp_path):
    cfg = CrawlConfig(
        target_url="http://127.0.0.1:1",
        mode=ExecutionMode.QUICK,
        max_pages=5,
        request_timeout=1.0,
        max_retries=0,
        rate_limit_seconds=0.0,
        use_browser=False,
        output_dir=str(tmp_path / "down"),
    )
    bp = run_webatlas(cfg)
    assert bp.coverage.inaccessible_routes >= 1
    assert bp.coverage.analyzed_pages == 0
