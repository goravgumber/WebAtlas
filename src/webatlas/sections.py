"""Page Section Extraction Engine for WebAtlas."""

from __future__ import annotations

import re
from typing import Iterable

from bs4 import BeautifulSoup, Tag

from webatlas.models import (
    ConfidenceLevel,
    CTAItem,
    Evidence,
    MediaItem,
    SectionRecord,
)
from webatlas.safety import sanitize_untrusted_text
from webatlas.url_utils import url_to_slug

SECTION_KEYWORDS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("hero", "Hero Section", "Introduce the page value proposition and primary CTA", ("hero", "banner", "jumbotron", "masthead")),
    ("about", "About & Company Story", "Explain company background, story, or identity", ("about", "story", "who-we-are", "company", "overview")),
    ("mission", "Mission & Vision", "Communicate mission, vision, or core values", ("mission", "vision", "values")),
    ("features", "Features Section", "Highlight product or platform capabilities", ("feature", "features", "capabilities", "benefits")),
    ("services", "Services Section", "Present services or solutions offered", ("service", "services", "solutions", "offerings")),
    ("products", "Products Section", "Showcase products or catalog items", ("product", "products", "catalog", "showcase")),
    ("statistics", "Statistics & Metrics", "Display key numbers, metrics, or social proof stats", ("stat", "stats", "metrics", "numbers", "impact")),
    ("pricing", "Pricing Section", "Present pricing tiers, plans, or packages", ("pricing", "plans", "tiers", "packages")),
    ("testimonials", "Testimonials & Reviews", "Show customer quotes, reviews, or case studies", ("testimonial", "testimonials", "reviews", "quotes", "customers")),
    ("team", "Team & Leadership", "Introduce team members or leadership", ("team", "leadership", "people", "founders")),
    ("portfolio", "Portfolio & Case Studies", "Showcase past work, projects, or case studies", ("portfolio", "projects", "work", "case-stud")),
    ("faq", "FAQ Section", "Answer frequently asked questions", ("faq", "questions", "accordion")),
    ("newsletter", "Newsletter Signup", "Capture email subscriptions or updates", ("newsletter", "subscribe", "mailing")),
    ("contact", "Contact Section", "Provide contact details or inquiry form", ("contact", "get-in-touch", "reach-out")),
    ("final_cta", "Call to Action", "Drive final conversion action", ("cta", "get-started", "ready-to")),
]


def _build_selector(tag: Tag) -> str:
    if tag.get("id"):
        return f"#{tag['id']}"
    classes = tag.get("class") or []
    if classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2])}"
    return tag.name


def _classify_section(tag: Tag, order: int, heading: str | None, is_first_main: bool) -> tuple[str, str, str]:
    """Infer section type, human-readable name, and purpose from tag attributes and text."""
    attrs_blob = " ".join(
        [
            str(tag.get("id") or ""),
            " ".join(str(c) for c in (tag.get("class") or [])),
            str(tag.get("aria-label") or ""),
            (heading or ""),
        ]
    ).lower()

    if tag.name == "nav" and order == 1:
        return "header", "Site Header & Navigation", "Provide primary site navigation and branding"
    if tag.name == "header":
        if "hero" in attrs_blob and not tag.find("nav"):
            return "hero", "Hero Section", "Introduce the page value proposition and primary CTA"
        return "header", "Site Header & Navigation", "Provide primary site navigation and branding"
    if tag.name == "footer":
        return "footer", "Site Footer", "Provide secondary navigation, legal links, and company info"

    for sec_type, sec_name, purpose, keywords in SECTION_KEYWORDS:
        if any(kw in attrs_blob for kw in keywords):
            return sec_type, sec_name, purpose

    if is_first_main and order <= 2 and tag.find("h1"):
        return "hero", "Hero Section", "Introduce the page value proposition and primary CTA"

    # Descriptive fallback for unnamed/unusual sections
    if heading:
        clean_h = sanitize_untrusted_text(heading, max_len=48)
        return "custom", f"Section: {clean_h}", f"Present content related to '{clean_h}'"
    if tag.get("aria-label"):
        label = sanitize_untrusted_text(str(tag["aria-label"]), max_len=48)
        return "custom", f"Section: {label}", f"Present '{label}' content"
    return "custom", f"Content Section {order}", "Present page content block"


def _detect_ui_components(tag: Tag) -> list[str]:
    components: list[str] = []
    if tag.name == "header" or tag.find("nav"):
        components.append("NavigationMenu")
    if tag.find("form"):
        components.append("Form")
    if tag.find(attrs={"role": "tablist"}) or tag.select("[data-tab], .tabs"):
        components.append("Tabs")
    if tag.find("details") or tag.select("[aria-expanded], .accordion"):
        components.append("Accordion")
    if tag.select("[role='dialog'], .modal"):
        components.append("Modal")
    if tag.select(".card, [class*='card']"):
        components.append("Card")
    if tag.select("button, .btn, a[class*='btn'], a[class*='button']"):
        components.append("Button")
    if tag.select("table"):
        components.append("Table")
    if tag.select("ul, ol") and len(tag.find_all("li")) >= 3:
        components.append("List")
    return list(dict.fromkeys(components))


def _detect_layout_hint(tag: Tag) -> str:
    classes = " ".join(str(c) for c in (tag.get("class") or [])).lower()
    style = str(tag.get("style") or "").lower()
    blob = f"{classes} {style}"
    if "grid" in blob or len(tag.select("[class*='grid'], [class*='col-']")) > 0:
        return "grid"
    if "flex" in blob:
        return "flex"
    if len(tag.find_all(["article", "li"])) >= 3:
        return "multi_item_collection"
    return "stacked_block"


def _candidate_section_tags(soup: BeautifulSoup) -> list[Tag]:
    """Collect ordered top-level structural sections without duplicating nested children."""
    body = soup.body or soup
    candidates: list[Tag] = []

    # Find primary site header or top-level navbar (e.g. Docusaurus <nav class="navbar">)
    top_nav = body.find("nav", class_=lambda c: c and "navbar" in str(c).lower())
    header = body.find("header")
    if isinstance(top_nav, Tag):
        candidates.append(top_nav)
    if isinstance(header, Tag) and header not in candidates:
        candidates.append(header)

    main = body.find("main")
    container = main if isinstance(main, Tag) else body

    direct_blocks: Iterable[Tag] = [
        child
        for child in container.children
        if isinstance(child, Tag)
        and child.name not in ("script", "style", "noscript", "template", "footer")
        and child not in candidates
    ]

    for block in direct_blocks:
        if block.name in ("section", "article", "aside", "nav", "header"):
            candidates.append(block)
        elif block.name == "div":
            nested_sections = block.find_all(["section", "header"], recursive=False)
            if nested_sections:
                for ns in nested_sections:
                    if ns not in candidates:
                        candidates.append(ns)
            elif block.get_text(strip=True) or block.find(["img", "form", "svg", "video"]):
                candidates.append(block)

    footer = body.find("footer")
    if isinstance(footer, Tag) and footer not in candidates:
        candidates.append(footer)

    # Fallback if page has no semantic blocks
    if not candidates and body.get_text(strip=True):
        candidates.append(body)

    return candidates


def extract_sections_from_html(
    html: str,
    page_url: str,
    *,
    rendered_with_browser: bool = False,
    screenshot_ref: str | None = None,
) -> list[SectionRecord]:
    """Extract ordered sections from a page's HTML."""
    if not html.strip():
        return []
    soup = BeautifulSoup(html, "html.parser")
    candidates = _candidate_section_tags(soup)
    page_slug = url_to_slug(page_url)
    sections: list[SectionRecord] = []
    seen_first_main = False

    for idx, tag in enumerate(candidates, start=1):
        h1 = tag.find("h1")
        h2 = tag.find("h2")
        h3 = tag.find("h3")
        primary_h = h1 or h2 or h3
        heading = sanitize_untrusted_text(primary_h.get_text(" ", strip=True), 160) if primary_h else None

        sub_tag = (h2 if h1 and h2 else h3) if primary_h else None
        subheading = sanitize_untrusted_text(sub_tag.get_text(" ", strip=True), 200) if sub_tag else None

        is_first_main = False
        if tag.name not in ("header", "footer") and not seen_first_main:
            is_first_main = True
            seen_first_main = True

        sec_type, sec_name, purpose = _classify_section(tag, idx, heading, is_first_main)

        descriptions: list[str] = []
        for p in tag.find_all("p", limit=4):
            txt = sanitize_untrusted_text(p.get_text(" ", strip=True), 300)
            if txt:
                descriptions.append(txt)

        media: list[MediaItem] = []
        for img in tag.find_all("img", limit=8):
            media.append(
                MediaItem(
                    type="image",
                    src=img.get("src"),
                    alt=sanitize_untrusted_text(img.get("alt"), 120) if img.get("alt") is not None else None,
                )
            )
        for vid in tag.find_all("video", limit=3):
            media.append(MediaItem(type="video", src=vid.get("src"), alt=None))

        ctas: list[CTAItem] = []
        for el in tag.find_all(["a", "button"], limit=10):
            label = sanitize_untrusted_text(el.get_text(" ", strip=True), 80)
            if not label:
                continue
            classes = " ".join(str(c) for c in (el.get("class") or [])).lower()
            if el.name == "button" or "btn" in classes or "cta" in classes or "button" in classes:
                ctas.append(
                    CTAItem(
                        label=label,
                        href=el.get("href"),
                        style_hint=classes[:60] or el.name,
                    )
                )

        interactive: list[str] = []
        for el in tag.find_all(["button", "input", "select", "textarea", "details"], limit=12):
            label = (
                el.get("aria-label")
                or el.get("name")
                or el.get("placeholder")
                or sanitize_untrusted_text(el.get_text(" ", strip=True), 40)
                or el.name
            )
            interactive.append(f"{el.name}:{label}")

        elements: list[str] = []
        if heading:
            elements.append("Heading")
        if subheading:
            elements.append("Subheading")
        if descriptions:
            elements.append("Description")
        if ctas:
            elements.append("CTA")
        if media:
            elements.append("Media")
        if tag.find("form"):
            elements.append("Form")
        if tag.find("nav"):
            elements.append("Navigation")

        ui_components = _detect_ui_components(tag)
        layout_hint = _detect_layout_hint(tag)
        bg_style = tag.get("style") or (" ".join(str(c) for c in (tag.get("class") or []) if "bg" in str(c).lower()) or None)

        sec_id = f"{page_slug}-{re.sub(r'[^a-z0-9]+', '-', sec_type).strip('-')}-{idx}"
        content_summary = descriptions[0] if descriptions else sanitize_untrusted_text(tag.get_text(" ", strip=True), 220) or None

        sections.append(
            SectionRecord(
                id=sec_id,
                name=sec_name,
                section_type=sec_type,
                order=idx,
                purpose=purpose,
                heading=heading,
                subheading=subheading,
                content_summary=content_summary,
                descriptions=descriptions,
                elements=elements,
                images_and_media=media,
                ctas=ctas,
                ui_components=ui_components,
                layout_structure=layout_hint,
                background_and_styling=str(bg_style)[:120] if bg_style else None,
                interactive_elements=interactive,
                interactions=[],
                evidence=Evidence(
                    source_url=page_url,
                    selector=_build_selector(tag),
                    screenshot=screenshot_ref,
                    snippet=sanitize_untrusted_text(tag.get_text(" ", strip=True), 160) or None,
                    discovery_method="browser_dom" if rendered_with_browser else "static_html",
                    verification_status="observed",
                    confidence=ConfidenceLevel.HIGH if rendered_with_browser else ConfidenceLevel.MEDIUM,
                ),
            )
        )

    return sections
