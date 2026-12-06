"""Tests for route discovery, nested nav, broken/redirected links, and query variations."""

from fixture_server import FixtureServer
from webatlas.discovery import discover_routes
from webatlas.models import CrawlConfig, DiscoveryStatus, ExecutionMode


def test_route_discovery_static():
    with FixtureServer() as srv:
        cfg = CrawlConfig(
            target_url=srv.base_url,
            mode=ExecutionMode.QUICK,
            max_depth=3,
            max_pages=25,
            rate_limit_seconds=0.0,
            use_browser=False,
        )
        res = discover_routes(cfg, browser=None)

    by_path = {r.normalized_path: r for r in res.routes}

    # Core pages
    assert by_path["/"].discovery_status == DiscoveryStatus.CONFIRMED
    assert by_path["/about"].discovery_status == DiscoveryStatus.CONFIRMED
    assert by_path["/services"].discovery_status == DiscoveryStatus.CONFIRMED
    assert by_path["/services/design"].discovery_status == DiscoveryStatus.CONFIRMED

    # Redirect, broken, orphan, anchor, query variation
    assert by_path["/old-about"].discovery_status == DiscoveryStatus.REDIRECTED
    assert by_path["/broken-link"].discovery_status == DiscoveryStatus.BROKEN
    assert by_path["/orphan"].discovery_status == DiscoveryStatus.ORPHAN
    assert by_path["/about?view=summary"].discovery_status == DiscoveryStatus.QUERY_VARIATION
    assert any(r.discovery_status == DiscoveryStatus.ANCHOR for r in res.routes)

    # External link captured separately and not crawled
    assert any("external.example.org" in item["target"] for item in res.external_links)
    assert all("external.example.org" not in r.url for r in res.routes)
