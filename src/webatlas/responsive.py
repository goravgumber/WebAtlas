"""Responsive Analysis & Screenshot Capture for WebAtlas."""

from __future__ import annotations

from pathlib import Path

from webatlas.browser import BrowserSession
from webatlas.models import ViewportAuditResult, ViewportSpec
from webatlas.url_utils import url_to_slug


def audit_page_viewports(
    page_url: str,
    viewports: list[ViewportSpec],
    output_dir: Path,
    browser: BrowserSession | None = None,
    *,
    capture_screenshots: bool = True,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, ViewportAuditResult]:
    """Inspect a page across configured viewports and capture PNG screenshots."""
    results: dict[str, ViewportAuditResult] = {}
    slug = url_to_slug(page_url)

    for vp in viewports:
        if browser is None or not browser.available or not capture_screenshots:
            reason = (
                browser.unavailable_reason
                if (browser is not None and not browser.available)
                else "Screenshot capture disabled or browser unavailable"
            )
            results[vp.name] = ViewportAuditResult(
                viewport=vp.name,
                width=vp.width,
                height=vp.height,
                status="skipped",
                error=reason,
            )
            continue

        shot_path = output_dir / "visual-audit" / vp.name / f"{slug}-{vp.name}.png"
        metrics = browser.capture_viewport(
            page_url, vp, shot_path, extra_headers=extra_headers
        )
        results[vp.name] = ViewportAuditResult(
            viewport=vp.name,
            width=vp.width,
            height=vp.height,
            status=metrics.get("status", "failed"),
            failure_category=metrics.get("failure_category"),
            readiness_fallback_used=bool(metrics.get("readiness_fallback_used", False)),
            horizontal_overflow=metrics.get("horizontal_overflow"),
            scroll_width=metrics.get("scroll_width"),
            inner_width=metrics.get("inner_width"),
            hidden_sections_count=metrics.get("hidden_sections_count"),
            mobile_nav_detected=metrics.get("mobile_nav_detected"),
            screenshot_path=metrics.get("screenshot_path"),
            error=metrics.get("error"),
        )

    return results
