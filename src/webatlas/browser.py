"""Optional Playwright Chromium browser manager with graceful static fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from webatlas.models import ViewportSpec


def _candidate_playwright_dirs() -> list[Path]:
    """Return standard Playwright browser cache directories without hardcoding usernames."""
    candidates: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            candidates.append(p)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        _add(Path(local_app_data) / "ms-playwright")

    # Handle isolated profile homes nested under <UserProfile>/AppData/Local/...
    for anchor in (Path.home(), Path(local_app_data) if local_app_data else Path.home()):
        parts_lower = [part.lower() for part in anchor.parts]
        if "appdata" in parts_lower:
            idx = parts_lower.index("appdata")
            if idx > 0:
                user_root = Path(*anchor.parts[:idx])
                _add(user_root / "AppData" / "Local" / "ms-playwright")

    username = os.environ.get("USERNAME")
    if username and os.name == "nt":
        sys_drive = os.environ.get("SystemDrive", "C:")
        _add(Path(f"{sys_drive}\\Users") / username / "AppData" / "Local" / "ms-playwright")

    _add(Path.home() / "AppData" / "Local" / "ms-playwright")
    _add(Path.home() / ".cache" / "ms-playwright")
    _add(Path.home() / "Library" / "Caches" / "ms-playwright")
    return candidates


def _has_chromium_install(cache_dir: Path) -> bool:
    if not cache_dir.is_dir():
        return False
    return any(
        entry.is_dir() and entry.name.startswith("chromium")
        for entry in cache_dir.iterdir()
    )


def resolve_playwright_browsers_path() -> str | None:
    """Resolve PLAYWRIGHT_BROWSERS_PATH if unset, respecting explicit configuration."""
    explicit = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if explicit:
        return explicit

    for candidate in _candidate_playwright_dirs():
        if _has_chromium_install(candidate):
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(candidate)
            return str(candidate)
    return None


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

            resolve_playwright_browsers_path()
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

    def _goto_with_fallback(
        self, page: Any, url: str
    ) -> tuple[Any, bool, str | None]:
        """Navigate with networkidle, falling back to domcontentloaded on timeout."""
        try:
            resp = page.goto(url, wait_until="networkidle", timeout=self.timeout_ms)
            page.wait_for_timeout(150)
            return resp, False, None
        except Exception as exc:
            err_str = str(exc)
            if "Timeout" not in err_str and "timeout" not in err_str:
                raise
            resp = page.goto(
                url, wait_until="domcontentloaded", timeout=self.timeout_ms
            )
            page.wait_for_timeout(500)
            return resp, True, err_str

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
            response, _, _ = self._goto_with_fallback(page, url)
            status = response.status if response else None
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

    def check_page_accessibility(
        self,
        url: str,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run sampled computed-style contrast and keyboard focus checks in Chromium."""
        if not self.available:
            return {}
        context = None
        try:
            context, page = self.new_page(extra_headers=extra_headers)
            self._goto_with_fallback(page, url)
            result = page.evaluate(
                """() => {
                    const parseRgb = (str) => {
                        if (!str) return null;
                        const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                        if (!m) return null;
                        const a = m[4] !== undefined ? parseFloat(m[4]) : 1;
                        if (a === 0) return null;
                        return [parseInt(m[1], 10), parseInt(m[2], 10), parseInt(m[3], 10), a];
                    };
                    const luminance = ([r, g, b]) => {
                        const [rs, gs, bs] = [r, g, b].map(c => {
                            const s = c / 255;
                            return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
                        });
                        return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
                    };
                    const contrastRatio = (c1, c2) => {
                        const l1 = luminance(c1);
                        const l2 = luminance(c2);
                        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                    };
                    const effectiveBg = (el) => {
                        let cur = el;
                        while (cur) {
                            const cs = window.getComputedStyle(cur);
                            if (cs.backgroundImage && cs.backgroundImage !== 'none') {
                                return null;
                            }
                            const bg = parseRgb(cs.backgroundColor);
                            if (bg && bg[3] > 0.2) return bg;
                            cur = cur.parentElement;
                        }
                        return [255, 255, 255, 1];
                    };

                    const lowContrast = [];
                    const seenContrast = new Set();
                    const hasDirectText = (el) =>
                        Array.from(el.childNodes).some(
                            n => n.nodeType === 3 && n.textContent && n.textContent.trim().length > 0
                        );
                    const textNodes = Array.from(document.querySelectorAll('h1, h2, h3, h4, p, span, a, button, li'))
                        .filter(el => el.offsetParent !== null && (hasDirectText(el) || el.children.length === 0) && (el.innerText || '').trim().length > 0)
                        .slice(0, 35);
                    for (const el of textNodes) {
                        const st = window.getComputedStyle(el);
                        const fg = parseRgb(st.color);
                        const bg = effectiveBg(el);
                        if (!fg || !bg) continue;
                        const ratio = contrastRatio(fg, bg);
                        const fs = parseFloat(st.fontSize) || 16;
                        const fw = parseInt(st.fontWeight, 10) || 400;
                        const isLarge = fs >= 24 || (fs >= 18.66 && fw >= 700);
                        const minReq = isLarge ? 3.0 : 4.5;
                        if (ratio < minReq) {
                            const txt = (el.innerText || '').trim().slice(0, 40);
                            const bgStr = `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`;
                            const key = `${el.tagName.toLowerCase()}|${txt}|${st.color}|${bgStr}`;
                            if (!seenContrast.has(key)) {
                                seenContrast.add(key);
                                lowContrast.push({
                                    tag: el.tagName.toLowerCase(),
                                    text: txt,
                                    color: st.color,
                                    background: bgStr,
                                    ratio: Math.round(ratio * 100) / 100,
                                    required: minReq
                                });
                            }
                        }
                    }

                    const missingFocus = [];
                    const focusables = Array.from(document.querySelectorAll('a[href], button, input, select, textarea'))
                        .filter(el => el.offsetParent !== null && !el.disabled)
                        .slice(0, 10);
                    for (const el of focusables) {
                        const before = window.getComputedStyle(el);
                        const beforeOutline = `${before.outlineStyle}|${before.outlineWidth}|${before.boxShadow}`;
                        el.focus();
                        const after = window.getComputedStyle(el);
                        const afterOutline = `${after.outlineStyle}|${after.outlineWidth}|${after.boxShadow}`;
                        if (beforeOutline === afterOutline && (after.outlineStyle === 'none' || after.outlineWidth === '0px')) {
                            missingFocus.push({
                                tag: el.tagName.toLowerCase(),
                                text: (el.innerText || el.getAttribute('aria-label') || el.getAttribute('name') || '').trim().slice(0, 40)
                            });
                        }
                    }
                    return { low_contrast_samples: lowContrast, missing_focus_samples: missingFocus };
                }"""
            )
            return result or {}
        except Exception:
            return {}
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
            _, fallback_used, timeout_note = self._goto_with_fallback(page, url)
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
            has_overflow = bool(metrics["horizontalOverflow"])
            if has_overflow:
                status = "failed"
                failure_category = "horizontal_overflow"
                error = (
                    f"Horizontal overflow detected (scrollWidth={metrics['scrollWidth']} > "
                    f"innerWidth={metrics['innerWidth']})"
                )
            elif fallback_used:
                status = "inconclusive"
                failure_category = "networkidle_timeout_fallback"
                error = "networkidle timed out; inspected via domcontentloaded fallback"
            else:
                status = "passed"
                failure_category = None
                error = None
            return {
                "status": status,
                "failure_category": failure_category,
                "readiness_fallback_used": fallback_used,
                "horizontal_overflow": has_overflow,
                "scroll_width": metrics["scrollWidth"],
                "inner_width": metrics["innerWidth"],
                "hidden_sections_count": metrics["hiddenSectionsCount"],
                "mobile_nav_detected": metrics["mobileNavDetected"],
                "screenshot_path": str(screenshot_path),
                "error": error,
            }
        except Exception as exc:
            err_str = str(exc)
            is_timeout = "Timeout" in err_str or "timeout" in err_str
            return {
                "status": "inconclusive" if is_timeout else "failed",
                "failure_category": "timeout" if is_timeout else "navigation_error",
                "readiness_fallback_used": False,
                "error": err_str,
            }
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    def check_page_accessibility(
        self,
        url: str,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run sampled computed-style contrast and keyboard focus checks in Chromium."""
        if not self.available:
            return {}
        context = None
        try:
            context, page = self.new_page(extra_headers=extra_headers)
            self._goto_with_fallback(page, url)
            result = page.evaluate(
                """() => {
                    const parseRgb = (str) => {
                        if (!str) return null;
                        const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                        if (!m) return null;
                        const a = m[4] !== undefined ? parseFloat(m[4]) : 1;
                        if (a === 0) return null;
                        return [parseInt(m[1], 10), parseInt(m[2], 10), parseInt(m[3], 10), a];
                    };
                    const luminance = ([r, g, b]) => {
                        const [rs, gs, bs] = [r, g, b].map(c => {
                            const s = c / 255;
                            return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
                        });
                        return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
                    };
                    const contrastRatio = (c1, c2) => {
                        const l1 = luminance(c1);
                        const l2 = luminance(c2);
                        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                    };
                    const effectiveBg = (el) => {
                        let cur = el;
                        while (cur) {
                            const cs = window.getComputedStyle(cur);
                            if (cs.backgroundImage && cs.backgroundImage !== 'none') {
                                return null;
                            }
                            const bg = parseRgb(cs.backgroundColor);
                            if (bg && bg[3] > 0.2) return bg;
                            cur = cur.parentElement;
                        }
                        return [255, 255, 255, 1];
                    };

                    const lowContrast = [];
                    const seenContrast = new Set();
                    const hasDirectText = (el) =>
                        Array.from(el.childNodes).some(
                            n => n.nodeType === 3 && n.textContent && n.textContent.trim().length > 0
                        );
                    const textNodes = Array.from(document.querySelectorAll('h1, h2, h3, h4, p, span, a, button, li'))
                        .filter(el => el.offsetParent !== null && (hasDirectText(el) || el.children.length === 0) && (el.innerText || '').trim().length > 0)
                        .slice(0, 35);
                    for (const el of textNodes) {
                        const st = window.getComputedStyle(el);
                        const fg = parseRgb(st.color);
                        const bg = effectiveBg(el);
                        if (!fg || !bg) continue;
                        const ratio = contrastRatio(fg, bg);
                        const fs = parseFloat(st.fontSize) || 16;
                        const fw = parseInt(st.fontWeight, 10) || 400;
                        const isLarge = fs >= 24 || (fs >= 18.66 && fw >= 700);
                        const minReq = isLarge ? 3.0 : 4.5;
                        if (ratio < minReq) {
                            const txt = (el.innerText || '').trim().slice(0, 40);
                            const bgStr = `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`;
                            const key = `${el.tagName.toLowerCase()}|${txt}|${st.color}|${bgStr}`;
                            if (!seenContrast.has(key)) {
                                seenContrast.add(key);
                                lowContrast.push({
                                    tag: el.tagName.toLowerCase(),
                                    text: txt,
                                    color: st.color,
                                    background: bgStr,
                                    ratio: Math.round(ratio * 100) / 100,
                                    required: minReq
                                });
                            }
                        }
                    }

                    const missingFocus = [];
                    const focusables = Array.from(document.querySelectorAll('a[href], button, input, select, textarea'))
                        .filter(el => el.offsetParent !== null && !el.disabled)
                        .slice(0, 10);
                    for (const el of focusables) {
                        const before = window.getComputedStyle(el);
                        const beforeOutline = `${before.outlineStyle}|${before.outlineWidth}|${before.boxShadow}`;
                        el.focus();
                        const after = window.getComputedStyle(el);
                        const afterOutline = `${after.outlineStyle}|${after.outlineWidth}|${after.boxShadow}`;
                        if (beforeOutline === afterOutline && (after.outlineStyle === 'none' || after.outlineWidth === '0px')) {
                            missingFocus.push({
                                tag: el.tagName.toLowerCase(),
                                text: (el.innerText || el.getAttribute('aria-label') || el.getAttribute('name') || '').trim().slice(0, 40)
                            });
                        }
                    }
                    return { low_contrast_samples: lowContrast, missing_focus_samples: missingFocus };
                }"""
            )
            return result or {}
        except Exception:
            return {}
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass
