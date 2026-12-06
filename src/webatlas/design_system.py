"""Design System Extraction Engine for WebAtlas."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from bs4 import BeautifulSoup

from webatlas.browser import BrowserSession


def _static_design_fallback(pages_html: dict[str, str]) -> dict[str, Any]:
    """Extract estimated design tokens from inline <style> blocks when browser is unavailable."""
    colors: Counter[str] = Counter()
    fonts: Counter[str] = Counter()
    radii: Counter[str] = Counter()

    for html in pages_html.values():
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        css_blob = "\n".join(style.get_text() for style in soup.find_all("style"))
        for hex_c in re.findall(r"#[0-9a-fA-F]{3,8}\b", css_blob):
            colors[hex_c.lower()] += 1
        for ff in re.findall(r"font-family\s*:\s*([^;}{]+)", css_blob, re.IGNORECASE):
            fonts[ff.strip()] += 1
        for br in re.findall(r"border-radius\s*:\s*([^;}{]+)", css_blob, re.IGNORECASE):
            radii[br.strip()] += 1

    return {
        "measurement_method": "estimated_from_css",
        "note": "Browser computed styles unavailable; values are estimated from inline CSS only.",
        "colors": {
            "observed_palette": [c for c, _ in colors.most_common(12)],
            "background_colors": [],
            "text_colors": [],
        },
        "typography": {
            "font_families": [f for f, _ in fonts.most_common(6)],
            "heading_hierarchy": {},
            "body_text": {},
        },
        "radii": [r for r, _ in radii.most_common(6)],
        "shadows": [],
        "layout": {
            "container_widths": [],
            "grid_systems_detected": [],
        },
        "buttons": [],
    }


def extract_design_system(
    sample_urls: list[str],
    pages_html: dict[str, str],
    browser: BrowserSession | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Extract computed design tokens via Playwright, or fall back to static CSS."""
    if browser is None or not browser.available or not sample_urls:
        return _static_design_fallback(pages_html)

    bg_colors: Counter[str] = Counter()
    text_colors: Counter[str] = Counter()
    accent_colors: Counter[str] = Counter()
    font_families: Counter[str] = Counter()
    radii: Counter[str] = Counter()
    shadows: Counter[str] = Counter()
    container_widths: Counter[str] = Counter()
    layout_modes: Counter[str] = Counter()
    heading_styles: dict[str, dict[str, str]] = {}
    body_style: dict[str, str] = {}
    button_samples: list[dict[str, str]] = []

    for url in sample_urls[:5]:
        context = None
        try:
            context, page = browser.new_page(extra_headers=extra_headers)
            page.goto(url, wait_until="networkidle", timeout=browser.timeout_ms)
            data = page.evaluate(
                """() => {
                    const pick = (el) => {
                        if (!el) return null;
                        const s = window.getComputedStyle(el);
                        return {
                            color: s.color,
                            backgroundColor: s.backgroundColor,
                            fontFamily: s.fontFamily,
                            fontSize: s.fontSize,
                            fontWeight: s.fontWeight,
                            lineHeight: s.lineHeight,
                            borderRadius: s.borderRadius,
                            boxShadow: s.boxShadow,
                            maxWidth: s.maxWidth,
                            display: s.display
                        };
                    };
                    const body = pick(document.body);
                    const headings = {};
                    for (const tag of ['h1', 'h2', 'h3']) {
                        const el = document.querySelector(tag);
                        if (el) headings[tag] = pick(el);
                    }
                    const buttons = Array.from(document.querySelectorAll('button, .btn, a[class*="btn"]'))
                        .slice(0, 6)
                        .map(el => pick(el))
                        .filter(Boolean);
                    const containers = Array.from(document.querySelectorAll('main, section, .container, [class*="container"]'))
                        .slice(0, 10)
                        .map(el => pick(el))
                        .filter(Boolean);
                    return { body, headings, buttons, containers };
                }"""
            )

            if data.get("body"):
                b = data["body"]
                body_style = {
                    "font_family": b["fontFamily"],
                    "font_size": b["fontSize"],
                    "font_weight": b["fontWeight"],
                    "line_height": b["lineHeight"],
                    "color": b["color"],
                    "background_color": b["backgroundColor"],
                }
                font_families[b["fontFamily"]] += 1
                bg_colors[b["backgroundColor"]] += 1
                text_colors[b["color"]] += 1

            for tag, st in (data.get("headings") or {}).items():
                if tag not in heading_styles:
                    heading_styles[tag] = {
                        "font_family": st["fontFamily"],
                        "font_size": st["fontSize"],
                        "font_weight": st["fontWeight"],
                        "line_height": st["lineHeight"],
                        "color": st["color"],
                    }
                font_families[st["fontFamily"]] += 1
                text_colors[st["color"]] += 1

            for btn in data.get("buttons") or []:
                accent_colors[btn["backgroundColor"]] += 1
                if btn["borderRadius"] and btn["borderRadius"] != "0px":
                    radii[btn["borderRadius"]] += 1
                if btn["boxShadow"] and btn["boxShadow"] != "none":
                    shadows[btn["boxShadow"]] += 1
                if len(button_samples) < 5:
                    button_samples.append(
                        {
                            "background_color": btn["backgroundColor"],
                            "color": btn["color"],
                            "border_radius": btn["borderRadius"],
                            "font_size": btn["fontSize"],
                            "font_weight": btn["fontWeight"],
                        }
                    )

            for cont in data.get("containers") or []:
                if cont["maxWidth"] and cont["maxWidth"] != "none":
                    container_widths[cont["maxWidth"]] += 1
                if cont["display"] in ("grid", "flex", "inline-flex"):
                    layout_modes[cont["display"]] += 1
                if cont["borderRadius"] and cont["borderRadius"] != "0px":
                    radii[cont["borderRadius"]] += 1
                if cont["boxShadow"] and cont["boxShadow"] != "none":
                    shadows[cont["boxShadow"]] += 1

        except Exception:
            continue
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    if not body_style and not heading_styles:
        return _static_design_fallback(pages_html)

    return {
        "measurement_method": "computed_style",
        "note": "Measured from rendered DOM via window.getComputedStyle in headless Chromium.",
        "colors": {
            "background_colors": [c for c, _ in bg_colors.most_common(6)],
            "text_colors": [c for c, _ in text_colors.most_common(6)],
            "accent_and_cta_colors": [c for c, _ in accent_colors.most_common(6)],
        },
        "typography": {
            "font_families": [f for f, _ in font_families.most_common(6)],
            "body_text": body_style,
            "heading_hierarchy": heading_styles,
        },
        "radii": [r for r, _ in radii.most_common(6)],
        "shadows": [s for s, _ in shadows.most_common(6)],
        "layout": {
            "container_widths": [w for w, _ in container_widths.most_common(6)],
            "grid_systems_detected": [m for m, _ in layout_modes.most_common(6)],
        },
        "buttons": button_samples,
    }
