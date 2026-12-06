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


def classify_page_type(url: str, html: str = "", title: str | None = None) -> str:
    """Classify a page into standard WebAtlas page types using URL structure first."""
    path = urlparse(url).path.lower().strip("/")
    segs = [s for s in path.split("/") if s]
    title_l = (title or "").lower()

    if not segs or path in ("index.html", "home"):
        return "landing_page"

    first = segs[0]
    if first in ("about", "about-us", "who-we-are", "company", "our-story", "team", "our-team", "leadership"):
        return "about_page"
    if first in ("pricing", "plans"):
        return "pricing"
    if first in ("contact", "contact-us", "support", "help"):
        return "contact_page"
    if first in ("login", "signin", "signup", "register", "auth"):
        return "authentication_page"
    if first in ("dashboard", "app"):
        return "dashboard"
    if first in ("docs", "documentation", "guide", "guides"):
        return "documentation"
    if first in ("privacy", "privacy-policy", "cookie-policy", "cookies", "terms", "terms-of-service", "legal"):
        return "legal_page"
    if first in ("careers", "jobs", "join-us"):
        return "careers_listing" if len(segs) == 1 else "careers_detail"
    if first in ("customer-stories", "case-studies", "clients", "portfolio"):
        return "case_study_listing" if len(segs) == 1 else "case_study"
    if first in ("blog", "news", "articles", "insights", "resources", "events", "webinars"):
        return "blog_listing" if len(segs) == 1 else "blog_article"
    if first in ("services", "capabilities", "solutions", "offerings"):
        return "service_listing" if len(segs) == 1 else "service_detail"
    if first in ("products", "product", "platform"):
        return "product_listing" if len(segs) == 1 else "product_detail"

    # Secondary segment/keyword checks (only for single-segment or unmatched prefixes)
    if len(segs) == 1:
        if any(k in first for k in ("about", "company", "team")):
            return "about_page"
        if any(k in first for k in ("pricing", "plans")):
            return "pricing"
        if any(k in first for k in ("contact",)):
            return "contact_page"
        if any(k in first for k in ("policy", "privacy", "terms", "cookie")):
            return "legal_page"
        if any(k in first for k in ("service", "capabilit", "solution")):
            return "service_listing"
        if any(k in first for k in ("product",)):
            return "product_listing"

    if "pricing" in title_l and len(segs) <= 2:
        return "pricing"
    return "other"


def infer_route_template(normalized_path: str, inferred_patterns: list[str] | None = None) -> str:
    """Assign a template group to a route path based on inferred patterns or path structure."""
    clean_path = normalized_path.split("?", 1)[0].split("#", 1)[0] or "/"
    if clean_path == "/":
        return "/"
    segs = [s for s in clean_path.strip("/").split("/") if s]
    if inferred_patterns and len(segs) >= 2:
        prefix = "/" + "/".join(segs[:-1]) + "/"
        for pat in inferred_patterns:
            if pat.startswith(prefix):
                return pat
    if len(segs) >= 2:
        return "/" + "/".join(segs[:-1]) + "/{slug}"
    return clean_path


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


def analyze_page_accessibility(
    html: str,
    page_url: str,
    route: str,
    browser_checks: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run automated accessibility checks on HTML and merge optional browser checks.

    Automated checks cover basic signals only and never claim complete WCAG compliance.
    """
    issues: list[dict[str, Any]] = []
    checks_summary: dict[str, Any] = {
        "images_total": 0,
        "images_missing_alt_attr": 0,
        "images_empty_alt": 0,
        "unnamed_buttons": 0,
        "unnamed_links": 0,
        "unlabeled_form_controls": 0,
        "heading_hierarchy_issues": 0,
        "positive_tabindex_count": 0,
        "low_contrast_samples": 0,
        "missing_focus_indicator_samples": 0,
    }

    if html.strip():
        soup = BeautifulSoup(html, "html.parser")

        # 1. Image alt attributes
        imgs = soup.find_all("img")
        checks_summary["images_total"] = len(imgs)
        missing_alt_srcs: list[str] = []
        empty_alt_count = 0
        for img in imgs:
            if not img.has_attr("alt"):
                src = img.get("src") or img.get("data-src") or "<inline-img>"
                missing_alt_srcs.append(sanitize_untrusted_text(str(src), 120))
            elif not str(img.get("alt") or "").strip():
                empty_alt_count += 1
        checks_summary["images_missing_alt_attr"] = len(missing_alt_srcs)
        checks_summary["images_empty_alt"] = empty_alt_count
        if missing_alt_srcs:
            issues.append(
                {
                    "check": "image_alt_attribute",
                    "severity": "high",
                    "route": route,
                    "url": page_url,
                    "count": len(missing_alt_srcs),
                    "evidence": missing_alt_srcs[:5],
                    "message": f"{len(missing_alt_srcs)} <img> element(s) missing alt attribute.",
                }
            )

        # 2. Accessible button names
        unnamed_btns: list[str] = []
        for btn in soup.find_all(lambda t: t.name == "button" or t.get("role") == "button"):
            text = btn.get_text(" ", strip=True)
            has_img_alt = any(
                img.get("alt") and str(img.get("alt")).strip()
                for img in btn.find_all("img")
            )
            has_name = bool(
                text
                or btn.get("aria-label")
                or btn.get("aria-labelledby")
                or btn.get("title")
                or has_img_alt
            )
            if not has_name:
                cls = ".".join(btn.get("class", [])[:2])
                sel = f"{btn.name}#{btn['id']}" if btn.get("id") else (f"{btn.name}.{cls}" if cls else btn.name)
                unnamed_btns.append(sel)
        checks_summary["unnamed_buttons"] = len(unnamed_btns)
        if unnamed_btns:
            issues.append(
                {
                    "check": "accessible_button_name",
                    "severity": "high",
                    "route": route,
                    "url": page_url,
                    "count": len(unnamed_btns),
                    "evidence": unnamed_btns[:5],
                    "message": f"{len(unnamed_btns)} button(s) lack an accessible name.",
                }
            )

        # 3. Accessible link names
        unnamed_links: list[str] = []
        for a in soup.find_all("a", href=True):
            text = a.get_text(" ", strip=True)
            has_img_alt = any(
                img.get("alt") and str(img.get("alt")).strip()
                for img in a.find_all("img")
            )
            has_name = bool(
                text
                or a.get("aria-label")
                or a.get("aria-labelledby")
                or a.get("title")
                or has_img_alt
            )
            if not has_name:
                unnamed_links.append(sanitize_untrusted_text(str(a.get("href", "")), 80))
        checks_summary["unnamed_links"] = len(unnamed_links)
        if unnamed_links:
            issues.append(
                {
                    "check": "accessible_link_name",
                    "severity": "medium",
                    "route": route,
                    "url": page_url,
                    "count": len(unnamed_links),
                    "evidence": unnamed_links[:5],
                    "message": f"{len(unnamed_links)} link(s) lack an accessible name.",
                }
            )

        # 4. Form labels
        label_fors = {
            str(lbl.get("for"))
            for lbl in soup.find_all("label")
            if lbl.get("for")
        }
        unlabeled_controls: list[str] = []
        for ctrl in soup.find_all(["input", "select", "textarea"]):
            ctype = str(ctrl.get("type") or "").lower()
            if ctrl.name == "input" and ctype in ("hidden", "submit", "button", "reset", "image"):
                continue
            ctrl_id = ctrl.get("id")
            has_label = bool(
                (ctrl_id and str(ctrl_id) in label_fors)
                or ctrl.find_parent("label")
                or ctrl.get("aria-label")
                or ctrl.get("aria-labelledby")
                or ctrl.get("title")
            )
            if not has_label:
                ident = ctrl.get("name") or ctrl_id or ctype or ctrl.name
                unlabeled_controls.append(sanitize_untrusted_text(str(ident), 60))
        checks_summary["unlabeled_form_controls"] = len(unlabeled_controls)
        if unlabeled_controls:
            issues.append(
                {
                    "check": "form_control_label",
                    "severity": "high",
                    "route": route,
                    "url": page_url,
                    "count": len(unlabeled_controls),
                    "evidence": unlabeled_controls[:5],
                    "message": f"{len(unlabeled_controls)} form control(s) lack an explicit label or aria-label.",
                }
            )

        # 5. Heading hierarchy
        heading_tags = [
            int(h.name[1])
            for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
        ]
        h1_count = sum(1 for lvl in heading_tags if lvl == 1)
        h_issues: list[str] = []
        if h1_count == 0:
            h_issues.append("missing_h1")
        elif h1_count > 1:
            h_issues.append(f"multiple_h1 ({h1_count})")
        for prev, curr in zip(heading_tags, heading_tags[1:]):
            if curr - prev > 1:
                h_issues.append(f"skipped_level (h{prev}->h{curr})")
                break
        checks_summary["heading_hierarchy_issues"] = len(h_issues)
        if h_issues:
            issues.append(
                {
                    "check": "heading_hierarchy",
                    "severity": "medium",
                    "route": route,
                    "url": page_url,
                    "count": len(h_issues),
                    "evidence": h_issues,
                    "message": f"Heading hierarchy issue(s): {', '.join(h_issues)}.",
                }
            )

        # 6. Positive tabindex
        pos_tab = []
        for el in soup.find_all(attrs={"tabindex": True}):
            try:
                val = int(str(el.get("tabindex")).strip())
                if val > 0:
                    pos_tab.append(f"{el.name}[tabindex={val}]")
            except ValueError:
                pass
        checks_summary["positive_tabindex_count"] = len(pos_tab)
        if pos_tab:
            issues.append(
                {
                    "check": "positive_tabindex",
                    "severity": "medium",
                    "route": route,
                    "url": page_url,
                    "count": len(pos_tab),
                    "evidence": pos_tab[:5],
                    "message": f"{len(pos_tab)} element(s) use positive tabindex > 0.",
                }
            )

    # 7. Merge browser-computed accessibility checks (contrast & focus)
    if browser_checks:
        contrast_samples = browser_checks.get("low_contrast_samples") or []
        checks_summary["low_contrast_samples"] = len(contrast_samples)
        if contrast_samples:
            issues.append(
                {
                    "check": "text_contrast",
                    "severity": "medium",
                    "route": route,
                    "url": page_url,
                    "count": len(contrast_samples),
                    "evidence": contrast_samples[:5],
                    "message": f"{len(contrast_samples)} sampled text element(s) had estimated contrast ratio below threshold.",
                }
            )
        focus_samples = browser_checks.get("missing_focus_samples") or []
        checks_summary["missing_focus_indicator_samples"] = len(focus_samples)
        if focus_samples:
            issues.append(
                {
                    "check": "keyboard_focus_indicator",
                    "severity": "medium",
                    "route": route,
                    "url": page_url,
                    "count": len(focus_samples),
                    "evidence": focus_samples[:5],
                    "message": f"{len(focus_samples)} sampled focusable element(s) showed no visible outline/box-shadow change on focus.",
                }
            )

    return {
        "summary": checks_summary,
        "issues": issues,
        "disclaimer": (
            "Automated checks cover basic structural and sampled computed-style signals only "
            "and never establish complete WCAG compliance."
        ),
    }
