"""Regression tests for WebAtlas audit accuracy and reporting improvements."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from fixture_server import FixtureServer
from webatlas.browser import BrowserSession
from webatlas.cli import run_webatlas
from webatlas.design_system import _is_transparent, _normalize_radius, extract_design_system
from webatlas.interactions import _classify_click_blocker, analyze_page_interactions
from webatlas.models import CrawlConfig, DiscoveryStatus, ExecutionMode, ViewportSpec
from webatlas.seo_nav import analyze_page_accessibility, classify_page_type, infer_route_template
from webatlas.validation import validate_output_directory


def _browser_is_available() -> bool:
    with BrowserSession(enabled=True, timeout_ms=5000) as b:
        return b.available


def test_page_type_and_template_classification():
    assert classify_page_type("https://advaiya.com/", "", None) == "landing_page"
    assert classify_page_type("https://advaiya.com/who-we-are", "", None) == "about_page"
    assert classify_page_type("https://advaiya.com/customer-stories", "", None) == "case_study_listing"
    assert (
        classify_page_type(
            "https://advaiya.com/customer-stories/100-erp-support-engagement-company",
            "",
            None,
        )
        == "case_study"
    )
    assert classify_page_type("https://advaiya.com/careers/find-jobs", "", None) == "careers_detail"
    assert classify_page_type("https://advaiya.com/cookie-policy", "", None) == "legal_page"
    assert classify_page_type("https://advaiya.com/capabilities", "", None) == "service_listing"
    assert infer_route_template("/customer-stories/foo-bar", ["/customer-stories/{slug}"]) == "/customer-stories/{slug}"


def test_coverage_intelligence_tracks_skipped_and_excluded_routes(tmp_path):
    out_dir = tmp_path / "cov-out"
    with FixtureServer() as srv:
        cfg = CrawlConfig(
            target_url=srv.base_url,
            mode=ExecutionMode.QUICK,
            max_depth=3,
            max_pages=2,
            excluded_patterns=[r"/contact"],
            rate_limit_seconds=0.0,
            use_browser=False,
            capture_screenshots=False,
            output_dir=str(out_dir),
        )
        bp = run_webatlas(cfg)

    assert bp.coverage.coverage_complete is False
    assert bp.coverage.analyzed_pages == 2
    assert bp.coverage.skipped_queued_urls > 0
    assert bp.coverage.skipped_pages > 0
    assert any(r.discovery_status == DiscoveryStatus.SKIPPED and not r.analyzed for r in bp.routes)
    assert any(r.discovery_status == DiscoveryStatus.EXCLUDED for r in bp.routes)
    assert bp.coverage.by_page_type
    assert bp.coverage.by_template
    assert bp.coverage.representative_uninspected_pages
    assert "Incomplete coverage" in (out_dir / "overview.md").read_text(encoding="utf-8")
    assert "Coverage Summary & Testing Limitations" in (
        out_dir / "redesign" / "redesign-brief.md"
    ).read_text(encoding="utf-8")


def test_accessibility_checks_and_disclaimer():
    html = """
    <html><body>
      <h2>Skipped H1</h2>
      <h4>Skipped H3</h4>
      <img src="/a.png">
      <img src="/b.png" alt="">
      <img src="/c.png" alt="Logo">
      <button></button>
      <a href="/go"></a>
      <form><input type="text" name="email"></form>
      <div tabindex="3">Bad order</div>
    </body></html>
    """
    res = analyze_page_accessibility(
        html,
        "https://example.com/test",
        "/test",
        browser_checks={
            "low_contrast_samples": [{"tag": "p", "ratio": 2.1, "required": 4.5}],
            "missing_focus_samples": [{"tag": "button", "text": "Submit"}],
        },
    )
    checks = {i["check"]: i for i in res["issues"]}
    assert "image_alt_attribute" in checks
    assert checks["image_alt_attribute"]["count"] == 1
    assert "accessible_button_name" in checks
    assert "accessible_link_name" in checks
    assert "form_control_label" in checks
    assert "heading_hierarchy" in checks
    assert "positive_tabindex" in checks
    assert "text_contrast" in checks
    assert "keyboard_focus_indicator" in checks
    assert "never establish complete WCAG compliance" in res["disclaimer"]


def test_design_system_normalization_and_static_evidence():
    assert _normalize_radius("3.35544e+07px") == "9999px (pill)"
    assert _normalize_radius("8px") == "8px"
    assert _is_transparent("rgba(0, 0, 0, 0)") is True
    assert _is_transparent("rgb(217, 32, 56)") is False

    html = """
    <html><head><style>
      @media (min-width: 768px) { .card { border-radius: 99999px; gap: 16px; color: #112233; } }
    </style></head><body></body></html>
    """
    ds = extract_design_system([], {"https://example.com/": html}, browser=None)
    assert ds["measurement_method"] == "estimated_from_css"
    assert "9999px (pill)" in ds["radii"]
    assert "768px" in ds["layout"]["responsive_breakpoints"]
    assert ds["colors"]["confidence"] in ("low", "medium", "high")
    assert "evidence" in ds["colors"]


def test_click_blocker_classification():
    status, blocker = _classify_click_blocker(
        RuntimeError('Locator.click: <div role="region" aria-label="Cookie consent"> intercepts pointer events')
    )
    assert status == "blocked"
    assert blocker is not None and "Cookie consent" in blocker

    status2, blocker2 = _classify_click_blocker(RuntimeError("Element detached from DOM"))
    assert status2 == "failed"
    assert blocker2 is None


def test_browser_blocked_overlay_and_responsive_overflow(tmp_path):
    if not _browser_is_available():
        pytest.skip("Playwright Chromium unavailable")

    class _OverlayHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = """<!doctype html>
            <html>
              <head>
                <style>
                  body { margin: 0; font-family: Arial, sans-serif; }
                  .wide { width: 1200px; height: 40px; background: #eee; }
                  .cookie-overlay {
                    position: fixed; inset: 0; z-index: 999;
                    background: rgba(0,0,0,0.4);
                  }
                </style>
              </head>
              <body>
                <h1>Overlay & Overflow Test</h1>
                <div class="wide">Wide content</div>
                <button role="tab" aria-selected="true">Tab One</button>
                <button role="tab" aria-selected="false">Tab Two</button>
                <div role="region" aria-label="Cookie consent" class="cookie-overlay">Cookie consent</div>
              </body>
            </html>""".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _OverlayHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{server.server_address[1]}/"
        with BrowserSession(enabled=True, timeout_ms=5000) as browser:
            ints = analyze_page_interactions(base_url, "/", "", browser=browser)
            tab_ints = [i for i in ints if i.element_type == "tab"]
            assert tab_ints
            assert all(i.status == "blocked" for i in tab_ints)
            assert any(i.keyboard_tested for i in tab_ints)

            shot = tmp_path / "mobile.png"
            vp = browser.capture_viewport(
                base_url, ViewportSpec(name="mobile", width=390, height=844), shot
            )
            assert vp["status"] == "failed"
            assert vp["failure_category"] == "horizontal_overflow"
            assert vp["horizontal_overflow"] is True
            assert shot.exists()

            a11y = browser.check_page_accessibility(base_url)
            assert isinstance(a11y.get("low_contrast_samples"), list)
    finally:
        server.shutdown()
        server.server_close()


def test_sample_output_still_validates():
    sample_dir = Path(__file__).resolve().parents[1] / "examples" / "sample-output"
    report = validate_output_directory(sample_dir)
    assert report
    for path, errors in report.items():
        assert errors == [], f"Validation errors in {path}: {errors}"


def test_playwright_auto_discovery_respects_explicit_env(monkeypatch):
    from webatlas.browser import resolve_playwright_browsers_path

    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", "C:\\custom\\pw-cache")
    assert resolve_playwright_browsers_path() == "C:\\custom\\pw-cache"


def test_runner_actionable_error_when_browser_missing(tmp_path):
    import os
    import subprocess
    import sys

    repo_root = Path(__file__).resolve().parents[1]
    runner = repo_root / "skills" / "webatlas" / "scripts" / "run_webatlas.py"
    env = {
        **os.environ,
        "PLAYWRIGHT_BROWSERS_PATH": str(tmp_path / "nonexistent-pw-cache"),
    }
    res = subprocess.run(
        [sys.executable, str(runner), "https://example.com", "--mode", "quick"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 2
    assert "playwright install chromium" in res.stderr.lower()
    assert "--no-browser" in res.stderr
