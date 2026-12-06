"""Content/SEO extraction, page classification, navigation IA, and component inventory."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from webatlas.models import HeadingHierarchy, PageRecord, RouteRecord, SEOMetadata
from webatlas.safety import sanitize_untrusted_text
from webatlas.url_utils import is_internal_url, normalize_url


def classify_page_type(url: str, html: str, title: str | None) -> str:
    """Classify a page into standard WebAtlas page types."""
    path = urlparse(url).path.lower().strip("/")
    title_l = (title or "").lower()

    if not path or path in ("index.html", "home"):
        return "landing_page"
    if any(k in path for k in ("about", "company", "story", "team")):
        return "about_page"
    if "pricing" in path or "plans" in path:
        return "pricing"
    if "contact" in path or "support" in path:
        return "contact_page"
    if any(k in path for k in ("login", "signin", "signup", "register", "auth")):
        return "authentication_page"
    if "dashboard" in path or "app" == path:
        return "dashboard"
    if "docs" in path or "documentation" in path or "guide" in path:
        return "documentation"
    if "blog" in path or "news" in path or "articles" in path:
        segs = [s for s in path.split("/") if s]
        return "blog_listing" if len(segs) <= 1 else "blog_article"
    if "service" in path:
        segs = [s for s in path.split("/") if s]
        return "service_listing" if len(segs) <= 1 else "service_detail"
    if "product" in path:
        segs = [s for s in path.split("/") if s]
        return "product_listing" if len(segs) <= 1 else "product_detail"
    if "pricing" in title_l:
        return "pricing"
    return "other"


def extract_seo_metadata(
    html: str, page_url: str, allowed_domains: list[str] | None = None
) -> SEOMetadata:
    """Extract SEO, Open Graph, JSON-LD, headings, and link counts from HTML."""
    if not html.strip():
        return SEOMetadata()
    soup = BeautifulSoup(html, "html.parser")

    title_el = soup.find("title")
    title = sanitize_untrusted_text(title_el.get_text(" ", strip=True), 200) if title_el else None

    meta_desc_el = soup.find("meta", attrs={"name": lambda n: n and n.lower() == "description"})
    meta_desc = (
        sanitize_untrusted_text(meta_desc_el.get("content"), 320)
        if meta_desc_el and meta_desc_el.get("content")
        else None
    )

    canon_el = soup.find("link", rel=lambda r: r and "canonical" in r)
    canonical = (
        urljoin(page_url, canon_el["href"].strip())
        if canon_el and canon_el.get("href")
        else None
    )

    headings = HeadingHierarchy(
        h1=[sanitize_untrusted_text(h.get_text(" ", strip=True), 160) for h in soup.find_all("h1")],
        h2=[sanitize_untrusted_text(h.get_text(" ", strip=True), 160) for h in soup.find_all("h2")],
        h3=[sanitize_untrusted_text(h.get_text(" ", strip=True), 160) for h in soup.find_all("h3")],
    )

    og: dict[str, str] = {}
    for meta in soup.find_all("meta", attrs={"property": lambda p: p and p.startswith("og:")}):
        prop = meta.get("property")
        content = meta.get("content")
        if prop and content:
            og[str(prop)] = sanitize_untrusted_text(str(content), 300)

    structured_data: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if raw and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    structured_data.append(parsed)
                elif isinstance(parsed, list):
                    structured_data.extend([item for item in parsed if isinstance(item, dict)])
            except Exception:
                pass

    imgs = soup.find_all("img")
    with_alt = sum(1 for i in imgs if i.get("alt") and str(i.get("alt")).strip())
    alt_cov = {"total": len(imgs), "with_alt": with_alt, "missing_alt": len(imgs) - with_alt}

    internal_count = 0
    external_count = 0
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        abs_u = urljoin(page_url, href)
        if is_internal_url(abs_u, page_url, allowed_domains):
            internal_count += 1
        else:
            external_count += 1

    return SEOMetadata(
        title=title,
        meta_description=meta_desc,
        canonical_url=canonical,
        headings=headings,
        open_graph=og,
        structured_data=structured_data,
        image_alt_coverage=alt_cov,
        internal_links_count=internal_count,
        external_links_count=external_count,
    )


def build_navigation_map(
    routes: list[RouteRecord],
    pages_html: dict[str, str],
    root_url: str,
    inbound_links: dict[str, set[str]],
    outbound_links: dict[str, set[str]],
) -> dict[str, Any]:
    """Reconstruct primary, secondary, dropdown, footer nav, breadcrumbs, and page graph."""
    primary_nav: list[dict[str, Any]] = []
    footer_nav: list[dict[str, str]] = []
    breadcrumbs_detected: list[dict[str, Any]] = []

    root_norm = normalize_url(root_url)
    home_html = pages_html.get(root_norm) or next(iter(pages_html.values()), "")
    if home_html:
        soup = BeautifulSoup(home_html, "html.parser")
        header = soup.find("header") or soup.find("nav")
        if header:
            for a in header.find_all("a", href=True):
                label = sanitize_untrusted_text(a.get_text(" ", strip=True), 80)
                if label:
                    primary_nav.append(
                        {
                            "label": label,
                            "href": urljoin(root_norm, a["href"].strip()),
                            "in_dropdown": bool(a.find_parent(class_=lambda c: c and "dropdown" in str(c).lower())),
                        }
                    )
        footer = soup.find("footer")
        if footer:
            for a in footer.find_all("a", href=True):
                label = sanitize_untrusted_text(a.get_text(" ", strip=True), 80)
                if label:
                    footer_nav.append(
                        {
                            "label": label,
                            "href": urljoin(root_norm, a["href"].strip()),
                        }
                    )

    for page_u, html in pages_html.items():
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        bc = soup.find(attrs={"aria-label": lambda l: l and "breadcrumb" in l.lower()}) or soup.find(
            class_=lambda c: c and "breadcrumb" in str(c).lower()
        )
        if bc:
            items = [
                sanitize_untrusted_text(el.get_text(" ", strip=True), 60)
                for el in bc.find_all(["a", "span", "li"])
                if el.get_text(strip=True)
            ]
            if items:
                breadcrumbs_detected.append({"page": page_u, "trail": list(dict.fromkeys(items))})

    orphans = [r.url for r in routes if r.discovery_status.value == "orphan"]
    edges = [
        {"from": src, "to": dst}
        for src, targets in outbound_links.items()
        for dst in sorted(targets)
    ]

    return {
        "primary_navigation": primary_nav,
        "footer_navigation": footer_nav,
        "breadcrumbs": breadcrumbs_detected,
        "orphan_pages": orphans,
        "page_relationships": edges,
        "inbound_counts": {k: len(v) for k, v in inbound_links.items()},
    }


def build_component_inventory(pages: list[PageRecord]) -> dict[str, Any]:
    """Inventory UI components across pages, distinguishing confirmed vs unverified reuse."""
    occurrences: dict[str, list[dict[str, str]]] = defaultdict(list)

    for page in pages:
        for sec in page.sections:
            if sec.section_type == "header":
                occurrences["MainHeader"].append({"page": page.route, "section_id": sec.id})
            elif sec.section_type == "footer":
                occurrences["MainFooter"].append({"page": page.route, "section_id": sec.id})
            for comp in sec.ui_components:
                occurrences[comp].append({"page": page.route, "section_id": sec.id})

    inventory: list[dict[str, Any]] = []
    for comp_name, locs in sorted(occurrences.items()):
        unique_pages = sorted({loc["page"] for loc in locs})
        if comp_name in ("MainHeader", "MainFooter") and len(unique_pages) >= 2:
            reuse_status = "confirmed_structural_landmark_reuse"
        elif len(unique_pages) >= 2:
            reuse_status = "visually_similar_unverified"
        else:
            reuse_status = "single_page_occurrence"

        inventory.append(
            {
                "component": comp_name,
                "reuse_status": reuse_status,
                "pages_count": len(unique_pages),
                "pages": unique_pages,
                "occurrences": locs[:25],
            }
        )

    return {"components": inventory}
