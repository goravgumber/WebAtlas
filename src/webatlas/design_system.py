"""Design System Extraction Engine for WebAtlas."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from bs4 import BeautifulSoup

from webatlas.browser import BrowserSession


def _is_transparent(color: str | None) -> bool:
    if not color:
        return True
    c = color.strip().lower()
    return c in ("transparent", "rgba(0, 0, 0, 0)", "rgba(0,0,0,0)")


def _normalize_radius(radius: str) -> str:
    r = radius.strip()
    m = re.match(r"^([0-9.eE+-]+)px$", r)
    if m:
        try:
            val = float(m.group(1))
            if val >= 9999:
                return "9999px (pill)"
        except ValueError:
            pass
    return r


def _confidence_from_count(count: int, method: str) -> str:
    if method == "estimated_from_css":
        return "medium" if count >= 3 else "low"
    if count >= 3:
        return "high"
    if count >= 1:
        return "medium"
    return "low"


def _extract_media_breakpoints_from_html(pages_html: dict[str, str]) -> list[str]:
    bps: Counter[str] = Counter()
    for html in pages_html.values():
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        css_blob = "\n".join(style.get_text() for style in soup.find_all("style"))
        for m in re.findall(r"@media[^{]*\((?:min|max)-width\s*:\s*([^)]+)\)", css_blob, re.IGNORECASE):
            bps[m.strip()] += 1
    return [bp for bp, _ in bps.most_common(10)]


def _static_design_fallback(pages_html: dict[str, str]) -> dict[str, Any]:
    """Extract estimated design tokens from inline <style> blocks when browser is unavailable."""
    colors: Counter[str] = Counter()
    fonts: Counter[str] = Counter()
    radii: Counter[str] = Counter()
    gaps: Counter[str] = Counter()
    breakpoints = _extract_media_breakpoints_from_html(pages_html)
    sample_urls = list(pages_html.keys())[:5]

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
            radii[_normalize_radius(br.strip())] += 1
        for gp in re.findall(r"gap\s*:\s*([^;}{]+)", css_blob, re.IGNORECASE):
            gaps[gp.strip()] += 1

    return {
        "measurement_method": "estimated_from_css",
        "note": "Browser computed styles unavailable; values are estimated from inline CSS only.",
        "colors": {
            "observed_palette": [c for c, _ in colors.most_common(12)],
            "background_colors": [],
            "text_colors": [],
            "accent_and_cta_colors": [],
            "confidence": "low" if not colors else "medium",
            "evidence": {"source_urls": sample_urls, "sample_count": sum(colors.values())},
        },
        "typography": {
            "font_families": [f for f, _ in fonts.most_common(6)],
            "heading_hierarchy": {},
            "body_text": {},
            "confidence": "low" if not fonts else "medium",
            "evidence": {"source_urls": sample_urls, "sample_count": sum(fonts.values())},
        },
        "radii": [r for r, _ in radii.most_common(6)],
        "radii_tokens": [
            {"value": r, "count": c, "confidence": _confidence_from_count(c, "estimated_from_css")}
            for r, c in radii.most_common(8)
        ],
        "shadows": [],
        "shadow_tokens": [],
        "spacing": {
            "gap_values": [g for g, _ in gaps.most_common(6)],
            "padding_values": [],
            "confidence": "low",
            "evidence": {"source_urls": sample_urls},
        },
        "layout": {
            "container_widths": [],
            "grid_systems_detected": [],
            "section_layouts": [],
            "responsive_breakpoints": breakpoints,
            "confidence": "low",
            "evidence": {"source_urls": sample_urls},
        },
        "buttons": [],
        "cards": [],
        "repeated_patterns": [],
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
    padding_values: Counter[str] = Counter()
    gap_values: Counter[str] = Counter()
    breakpoints: Counter[str] = Counter()

    heading_styles: dict[str, dict[str, Any]] = {}
    body_style: dict[str, Any] = {}
    button_variants: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    card_variants: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    section_layout_counts: dict[tuple[str, str, str], dict[str, Any]] = {}
    inspected_urls: list[str] = []

    for bp in _extract_media_breakpoints_from_html(pages_html):
        breakpoints[bp] += 1

    for url in sample_urls[:5]:
        context = None
        try:
            context, page = browser.new_page(extra_headers=extra_headers)
            browser._goto_with_fallback(page, url)
            inspected_urls.append(url)
            data = page.evaluate(
                """() => {
                    const pick = (el) => {
                        if (!el) return null;
                        const s = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return {
                            tag: el.tagName.toLowerCase(),
                            text: (el.innerText || '').trim().slice(0, 40),
                            width: Math.round(rect.width),
                            height: Math.round(rect.height),
                            color: s.color,
                            backgroundColor: s.backgroundColor,
                            fontFamily: s.fontFamily,
                            fontSize: s.fontSize,
                            fontWeight: s.fontWeight,
                            lineHeight: s.lineHeight,
                            borderRadius: s.borderRadius,
                            boxShadow: s.boxShadow,
                            border: s.border,
                            padding: s.padding,
                            gap: s.gap,
                            maxWidth: s.maxWidth,
                            display: s.display,
                            gridTemplateColumns: s.gridTemplateColumns
                        };
                    };
                    const body = pick(document.body);
                    const headings = {};
                    for (const tag of ['h1', 'h2', 'h3', 'h4']) {
                        const el = document.querySelector(tag);
                        if (el) headings[tag] = pick(el);
                    }
                    const buttons = Array.from(document.querySelectorAll('button, .btn, a[class*="btn"], a[class*="button"]'))
                        .filter(el => {
                            const r = el.getBoundingClientRect();
                            return r.width > 0 && r.height > 0;
                        })
                        .slice(0, 12)
                        .map(el => pick(el))
                        .filter(Boolean);
                    const cards = Array.from(document.querySelectorAll('article, [class*="card" i], [class*="tile" i]'))
                        .filter(el => {
                            const r = el.getBoundingClientRect();
                            return r.width > 40 && r.height > 40;
                        })
                        .slice(0, 10)
                        .map(el => pick(el))
                        .filter(Boolean);
                    const containers = Array.from(document.querySelectorAll('main, section, .container, [class*="container"]'))
                        .slice(0, 15)
                        .map(el => pick(el))
                        .filter(Boolean);

                    const mediaQueries = [];
                    for (const sheet of Array.from(document.styleSheets || [])) {
                        try {
                            const rules = sheet.cssRules || [];
                            for (const rule of Array.from(rules)) {
                                if (rule.type === CSSRule.MEDIA_RULE && rule.conditionText) {
                                    mediaQueries.push(rule.conditionText);
                                }
                            }
                        } catch (e) {}
                    }
                    return { body, headings, buttons, cards, containers, mediaQueries: mediaQueries.slice(0, 40) };
                }"""
            )

            for mq in data.get("mediaQueries") or []:
                for m in re.findall(r"(?:min|max)-width\s*:\s*([^)\s]+)", mq, re.IGNORECASE):
                    breakpoints[m.strip()] += 1

            if data.get("body"):
                b = data["body"]
                body_style = {
                    "font_family": b["fontFamily"],
                    "font_size": b["fontSize"],
                    "font_weight": b["fontWeight"],
                    "line_height": b["lineHeight"],
                    "color": b["color"],
                    "background_color": b["backgroundColor"],
                    "evidence": {"source_url": url, "selector": "body"},
                    "confidence": "high",
                }
                font_families[b["fontFamily"]] += 1
                if not _is_transparent(b["backgroundColor"]):
                    bg_colors[b["backgroundColor"]] += 1
                if not _is_transparent(b["color"]):
                    text_colors[b["color"]] += 1

            for tag, st in (data.get("headings") or {}).items():
                if tag not in heading_styles:
                    heading_styles[tag] = {
                        "font_family": st["fontFamily"],
                        "font_size": st["fontSize"],
                        "font_weight": st["fontWeight"],
                        "line_height": st["lineHeight"],
                        "color": st["color"],
                        "evidence": {"source_url": url, "selector": tag},
                        "confidence": "high",
                    }
                font_families[st["fontFamily"]] += 1
                if not _is_transparent(st["color"]):
                    text_colors[st["color"]] += 1

            for btn in data.get("buttons") or []:
                if not _is_transparent(btn["backgroundColor"]):
                    accent_colors[btn["backgroundColor"]] += 1
                norm_r = _normalize_radius(btn["borderRadius"])
                if norm_r and norm_r != "0px":
                    radii[norm_r] += 1
                if btn["boxShadow"] and btn["boxShadow"] != "none":
                    shadows[btn["boxShadow"]] += 1
                if btn["padding"] and btn["padding"] != "0px":
                    padding_values[btn["padding"]] += 1

                key = (
                    btn["backgroundColor"],
                    btn["color"],
                    norm_r,
                    btn["fontSize"],
                    btn["fontWeight"],
                )
                entry = button_variants.setdefault(
                    key,
                    {
                        "background_color": btn["backgroundColor"],
                        "color": btn["color"],
                        "border_radius": norm_r,
                        "font_size": btn["fontSize"],
                        "font_weight": btn["fontWeight"],
                        "padding": btn["padding"],
                        "count": 0,
                        "sample_labels": [],
                        "evidence": {"source_urls": []},
                    },
                )
                entry["count"] += 1
                if btn.get("text") and btn["text"] not in entry["sample_labels"] and len(entry["sample_labels"]) < 4:
                    entry["sample_labels"].append(btn["text"])
                if url not in entry["evidence"]["source_urls"]:
                    entry["evidence"]["source_urls"].append(url)

            for card in data.get("cards") or []:
                norm_r = _normalize_radius(card["borderRadius"])
                if norm_r and norm_r != "0px":
                    radii[norm_r] += 1
                if card["boxShadow"] and card["boxShadow"] != "none":
                    shadows[card["boxShadow"]] += 1
                if card["padding"] and card["padding"] != "0px":
                    padding_values[card["padding"]] += 1
                ckey = (
                    card["backgroundColor"],
                    norm_r,
                    card["boxShadow"],
                    card["padding"],
                )
                centry = card_variants.setdefault(
                    ckey,
                    {
                        "background_color": card["backgroundColor"],
                        "border_radius": norm_r,
                        "box_shadow": card["boxShadow"],
                        "padding": card["padding"],
                        "count": 0,
                        "evidence": {"source_urls": []},
                    },
                )
                centry["count"] += 1
                if url not in centry["evidence"]["source_urls"]:
                    centry["evidence"]["source_urls"].append(url)

            for cont in data.get("containers") or []:
                if cont["maxWidth"] and cont["maxWidth"] != "none":
                    container_widths[cont["maxWidth"]] += 1
                if cont["display"] in ("grid", "flex", "inline-flex", "block"):
                    layout_modes[cont["display"]] += 1
                if cont["gap"] and cont["gap"] not in ("normal", "0px"):
                    gap_values[cont["gap"]] += 1
                if cont["padding"] and cont["padding"] != "0px":
                    padding_values[cont["padding"]] += 1
                norm_r = _normalize_radius(cont["borderRadius"])
                if norm_r and norm_r != "0px":
                    radii[norm_r] += 1
                if cont["boxShadow"] and cont["boxShadow"] != "none":
                    shadows[cont["boxShadow"]] += 1
                skey = (cont["display"], cont["maxWidth"], cont["gap"])
                sentry = section_layout_counts.setdefault(
                    skey,
                    {
                        "display": cont["display"],
                        "max_width": cont["maxWidth"],
                        "gap": cont["gap"],
                        "grid_template_columns": cont.get("gridTemplateColumns"),
                        "count": 0,
                        "evidence": {"source_urls": []},
                    },
                )
                sentry["count"] += 1
                if url not in sentry["evidence"]["source_urls"]:
                    sentry["evidence"]["source_urls"].append(url)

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

    buttons_list = sorted(button_variants.values(), key=lambda x: x["count"], reverse=True)[:8]
    for b in buttons_list:
        b["confidence"] = _confidence_from_count(b["count"], "computed_style")

    cards_list = sorted(card_variants.values(), key=lambda x: x["count"], reverse=True)[:6]
    for c in cards_list:
        c["confidence"] = _confidence_from_count(c["count"], "computed_style")

    sec_layouts_list = sorted(section_layout_counts.values(), key=lambda x: x["count"], reverse=True)[:8]
    for sl in sec_layouts_list:
        sl["confidence"] = _confidence_from_count(sl["count"], "computed_style")

    repeated_patterns: list[dict[str, Any]] = []
    if buttons_list:
        repeated_patterns.append(
            {
                "pattern": "button_system",
                "variants_detected": len(buttons_list),
                "evidence": {"source_urls": inspected_urls},
                "confidence": "high" if len(inspected_urls) >= 2 else "medium",
            }
        )
    if cards_list:
        repeated_patterns.append(
            {
                "pattern": "card_containers",
                "variants_detected": len(cards_list),
                "evidence": {"source_urls": inspected_urls},
                "confidence": "high" if sum(c["count"] for c in cards_list) >= 3 else "medium",
            }
        )

    return {
        "measurement_method": "computed_style",
        "note": "Measured from rendered DOM via window.getComputedStyle in headless Chromium.",
        "colors": {
            "background_colors": [c for c, _ in bg_colors.most_common(6)],
            "text_colors": [c for c, _ in text_colors.most_common(6)],
            "accent_and_cta_colors": [c for c, _ in accent_colors.most_common(6)],
            "confidence": "high" if inspected_urls else "low",
            "evidence": {"source_urls": inspected_urls},
        },
        "typography": {
            "font_families": [f for f, _ in font_families.most_common(6)],
            "body_text": body_style,
            "heading_hierarchy": heading_styles,
            "confidence": "high" if body_style else "medium",
            "evidence": {"source_urls": inspected_urls},
        },
        "radii": [r for r, _ in radii.most_common(6)],
        "radii_tokens": [
            {"value": r, "count": c, "confidence": _confidence_from_count(c, "computed_style")}
            for r, c in radii.most_common(8)
        ],
        "shadows": [s for s, _ in shadows.most_common(6)],
        "shadow_tokens": [
            {"value": s, "count": c, "confidence": _confidence_from_count(c, "computed_style")}
            for s, c in shadows.most_common(6)
        ],
        "spacing": {
            "padding_values": [p for p, _ in padding_values.most_common(8)],
            "gap_values": [g for g, _ in gap_values.most_common(8)],
            "confidence": "high" if (padding_values or gap_values) else "low",
            "evidence": {"source_urls": inspected_urls},
        },
        "layout": {
            "container_widths": [w for w, _ in container_widths.most_common(6)],
            "grid_systems_detected": [m for m, _ in layout_modes.most_common(6)],
            "section_layouts": sec_layouts_list,
            "responsive_breakpoints": [bp for bp, _ in breakpoints.most_common(10)],
            "breakpoints_evidence": {
                "measurement_method": "css_media_rules" if breakpoints else "none_observed",
                "source_urls": inspected_urls,
                "confidence": "high" if breakpoints else "low",
            },
            "confidence": "high" if container_widths or sec_layouts_list else "medium",
            "evidence": {"source_urls": inspected_urls},
        },
        "buttons": buttons_list,
        "cards": cards_list,
        "repeated_patterns": repeated_patterns,
    }
