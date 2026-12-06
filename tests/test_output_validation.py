"""End-to-end integration tests (including Playwright browser) and JSON Schema validation."""

from pathlib import Path

from fixture_server import FixtureServer
from webatlas.browser import BrowserSession
from webatlas.cli import run_webatlas
from webatlas.models import CrawlConfig, ExecutionMode
from webatlas.validation import validate_output_directory


def _browser_is_available() -> bool:
    with BrowserSession(enabled=True, timeout_ms=5000) as b:
        return b.available


def test_full_redesign_pipeline_with_browser_and_schema_validation(tmp_path):
    has_browser = _browser_is_available()
    out_dir = tmp_path / "webatlas-out"

    with FixtureServer() as srv:
        cfg = CrawlConfig(
            target_url=srv.base_url,
            mode=ExecutionMode.REDESIGN,
            max_depth=3,
            max_pages=20,
            rate_limit_seconds=0.0,
            use_browser=has_browser,
            capture_screenshots=has_browser,
            output_dir=str(out_dir),
        )
        bp = run_webatlas(cfg)

        # Ensure forms were NEVER submitted
        assert srv.form_submitted is False

    # Validate all generated JSON against schemas/*.schema.json
    validation_report = validate_output_directory(out_dir)
    assert validation_report, "Expected generated JSON files to validate"
    for file_path, errors in validation_report.items():
        assert errors == [], f"Schema validation errors in {file_path}: {errors}"

    # Verify required output artifacts exist
    assert (out_dir / "overview.md").exists()
    assert (out_dir / "discovery" / "routes.json").exists()
    assert (out_dir / "discovery" / "sitemap.md").exists()
    assert (out_dir / "discovery" / "navigation-map.json").exists()
    assert (out_dir / "components" / "design-system.json").exists()
    assert (out_dir / "components" / "component-inventory.json").exists()
    assert (out_dir / "functionality" / "interactions.json").exists()
    assert (out_dir / "functionality" / "forms.json").exists()
    assert (out_dir / "redesign" / "redesign-brief.md").exists()

    # Verify About page has multiple ordered sections
    about_pages = [p for p in bp.pages if p.route == "/about"]
    assert len(about_pages) == 1
    assert len(about_pages[0].sections) >= 4

    # Verify browser-only capabilities when Chromium is available
    if has_browser:
        route_paths = {r.normalized_path for r in bp.routes}
        assert "/spa-child" in route_paths, "JS-rendered link /spa-child should be discovered"
        assert bp.design_system.get("measurement_method") == "computed_style"
        assert set(bp.coverage.viewports_inspected) == {"desktop", "tablet", "mobile"}
        assert list((out_dir / "visual-audit" / "desktop").glob("*.png"))
        assert list((out_dir / "visual-audit" / "tablet").glob("*.png"))
        assert list((out_dir / "visual-audit" / "mobile").glob("*.png"))
        assert any(i.verified and i.element_type == "tab" for i in bp.interactions)
        assert any(i.safety_skipped and i.element_type == "form" for i in bp.interactions)
