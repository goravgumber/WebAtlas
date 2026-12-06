"""Optional Playwright Chromium browser manager with graceful static fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from webatlas.models import ViewportSpec


@dataclass
class BrowserFetchResult:
    url: str
    final_url: str
    status: int | None
    html: str
    rendered_links: list[str] = field(default_factory=list)
    canonical_url: str | None = None
    error: str | None = None


class BrowserSession:
    """Manages a single Playwright Chromium instance with clean shutdown."""

    def __init__(self, enabled: bool = True, timeout_ms: int = 15000) -> None:
        self.enabled = enabled
        self.timeout_ms = timeout_ms
        self._playwright = None
        self._browser = None
        self.available: bool = False
        self.unavailable_reason: str | None = None

    def __enter__(self) -> "BrowserSession":
        if not self.enabled:
            self.unavailable_reason = "Browser disabled by configuration"
            return self
        try:
            from playwright.sync_api import sync_playwright

            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)
            self.available = True
        except Exception as exc:
            self.available = False
            self.unavailable_reason = f"Playwright Chromium unavailable: {exc}"
            self._cleanup()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self._cleanup()

    def _cleanup(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        except Exception:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except Exception:
            pass
        self._browser = None
        self._playwright = None

    def new_page(
        self,
        viewport: ViewportSpec | None = None,
        extra_headers: dict[str, str] | None = None,
    ):
        """Create a new browser context and page."""
        if not self.available or self._browser is None:
            raise RuntimeError(self.unavailable_reason or "Browser not available")
        vp = (
            {"width": viewport.width, "height": viewport.height}
            if viewport
            else {"width": 1440, "height": 900}
        )
        context = self._browser.new_context(
            viewport=vp,
            extra_http_headers=extra_headers or {},
        )
        page = context.new_page()
        page.set_default_timeout(self.timeout_ms)
        return context, page

    def fetch_rendered(
        self,
        url: str,
        extra_headers: dict[str, str] | None = None,
    ) -> BrowserFetchResult:
        """Render a URL in headless Chromium and return DOM HTML + rendered links."""
        if not self.available:
            return BrowserFetchResult(
                url=url,
                final_url=url,
                status=None,
                html="",
                error=self.unavailable_reason or "Browser unavailable",
            )
        context = None
        try:
            context, page = self.new_page(extra_headers=extra_headers)
            response = page.goto(url, wait_until="networkidle", timeout=self.timeout_ms)
            status = response.status if response else None
            # Give client-side frameworks a brief moment to settle
            page.wait_for_timeout(150)
            html = page.content()
            final_url = page.url
            links = page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href]'))
                    .map(a => a.getAttribute('href'))
                    .filter(Boolean)"""
            )
            canonical = page.evaluate(
                """() => {
                    const el = document.querySelector('link[rel="canonical"]');
                    return el ? el.getAttribute('href') : null;
                }"""
            )
            return BrowserFetchResult(
                url=url,
                final_url=final_url,
                status=status,
                html=html,
                rendered_links=links or [],
                canonical_url=canonical,
            )
        except Exception as exc:
            return BrowserFetchResult(
                url=url,
                final_url=url,
                status=None,
                html="",
                error=str(exc),
            )
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    def capture_viewport(
        self,
        url: str,
        viewport: ViewportSpec,
        screenshot_path: Path,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Inspect a viewport and capture a PNG screenshot."""
        if not self.available:
            return {
                "status": "skipped",
                "error": self.unavailable_reason or "Browser unavailable",
            }
        context = None
        try:
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            context, page = self.new_page(viewport=viewport, extra_headers=extra_headers)
            page.goto(url, wait_until="networkidle", timeout=self.timeout_ms)
            page.wait_for_timeout(150)
            metrics = page.evaluate(
                """() => {
                    const doc = document.documentElement;
                    const scrollWidth = doc.scrollWidth;
                    const innerWidth = window.innerWidth;
                    const sections = Array.from(document.querySelectorAll('main section, section, header, footer'));
                    let hiddenCount = 0;
                    for (const s of sections) {
                        const style = window.getComputedStyle(s);
                        if (style.display === 'none' || style.visibility === 'hidden') {
                            hiddenCount++;
                        }
                    }
                    const mobileNav = Boolean(
                        document.querySelector(
                            '[aria-label*="menu" i], [class*="hamburger" i], [class*="mobile-nav" i], button[aria-expanded]'
                        )
                    );
                    return {
                        scrollWidth,
                        innerWidth,
                        horizontalOverflow: scrollWidth > innerWidth + 1,
                        hiddenSectionsCount: hiddenCount,
                        mobileNavDetected: mobileNav
                    };
                }"""
            )
            page.screenshot(path=str(screenshot_path), full_page=True)
            return {
                "status": "passed",
                "horizontal_overflow": metrics["horizontalOverflow"],
                "scroll_width": metrics["scrollWidth"],
                "inner_width": metrics["innerWidth"],
                "hidden_sections_count": metrics["hiddenSectionsCount"],
                "mobile_nav_detected": metrics["mobileNavDetected"],
                "screenshot_path": str(screenshot_path),
            }
        except Exception as exc:
            return {
                "status": "failed",
                "error": str(exc),
            }
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass
