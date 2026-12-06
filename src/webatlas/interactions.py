"""Safe Interactive Functionality Discovery for WebAtlas."""

from __future__ import annotations

from bs4 import BeautifulSoup

from webatlas.browser import BrowserSession
from webatlas.models import ConfidenceLevel, Evidence, InteractionRecord
from webatlas.safety import is_safe_interactive_control, sanitize_untrusted_text
from webatlas.url_utils import url_to_slug


def _static_interactions_from_html(
    html: str, page_url: str, route: str
) -> list[InteractionRecord]:
    """Extract unverified interactive elements from static HTML as a safe fallback."""
    if not html.strip():
        return []
    soup = BeautifulSoup(html, "html.parser")
    slug = url_to_slug(page_url)
    records: list[InteractionRecord] = []
    idx = 0

    for form in soup.find_all("form"):
        idx += 1
        fields = [
            f"{inp.get('name') or inp.get('id') or inp.name}({inp.get('type', inp.name)}"
            f"{',required' if inp.has_attr('required') else ''})"
            for inp in form.find_all(["input", "textarea", "select"])
        ]
        records.append(
            InteractionRecord(
                id=f"{slug}-form-{idx}",
                element_name=form.get("aria-label") or form.get("id") or f"Form {idx}",
                element_type="form",
                page=route,
                trigger="submit (not executed for safety)",
                observed_behavior=f"Form with {len(fields)} fields: {', '.join(fields[:8])}",
                destination_or_state=form.get("action") or "same_page",
                verified=False,
                safety_skipped=True,
                evidence=Evidence(
                    source_url=page_url,
                    selector=f"form#{form['id']}" if form.get("id") else "form",
                    discovery_method="static_html",
                    verification_status="safety_skipped_submission",
                    confidence=ConfidenceLevel.MEDIUM,
                ),
            )
        )

    for btn in soup.find_all("button"):
        idx += 1
        label = sanitize_untrusted_text(btn.get_text(" ", strip=True), 60) or btn.get("aria-label") or f"Button {idx}"
        safe, reason = is_safe_interactive_control("button", btn.get("type"), label)
        records.append(
            InteractionRecord(
                id=f"{slug}-btn-{idx}",
                element_name=str(label),
                element_type="button",
                page=route,
                trigger="click",
                observed_behavior=reason if not safe else "Detected button element (static inspection only)",
                destination_or_state=btn.get("aria-controls") or None,
                verified=False,
                safety_skipped=not safe,
                evidence=Evidence(
                    source_url=page_url,
                    selector=f"button#{btn['id']}" if btn.get("id") else "button",
                    discovery_method="static_html",
                    verification_status="unverified_static_only",
                    confidence=ConfidenceLevel.LOW,
                ),
            )
        )

    for tab in soup.select("[role='tab'], [data-tab]"):
        idx += 1
        label = sanitize_untrusted_text(tab.get_text(" ", strip=True), 60) or f"Tab {idx}"
        records.append(
            InteractionRecord(
                id=f"{slug}-tab-{idx}",
                element_name=label,
                element_type="tab",
                page=route,
                trigger="click",
                observed_behavior="Tab trigger detected in static DOM",
                destination_or_state=tab.get("aria-controls") or tab.get("data-tab"),
                verified=False,
                safety_skipped=False,
                evidence=Evidence(
                    source_url=page_url,
                    selector="[role='tab']",
                    discovery_method="static_html",
                    verification_status="unverified_static_only",
                    confidence=ConfidenceLevel.LOW,
                ),
            )
        )

    for det in soup.find_all("details"):
        idx += 1
        summary = det.find("summary")
        label = sanitize_untrusted_text(summary.get_text(" ", strip=True), 60) if summary else f"Accordion {idx}"
        records.append(
            InteractionRecord(
                id=f"{slug}-accordion-{idx}",
                element_name=label,
                element_type="accordion",
                page=route,
                trigger="click",
                observed_behavior="Native <details> disclosure element",
                destination_or_state="open" if det.has_attr("open") else "closed",
                verified=False,
                safety_skipped=False,
                evidence=Evidence(
                    source_url=page_url,
                    selector="details",
                    discovery_method="static_html",
                    verification_status="unverified_static_only",
                    confidence=ConfidenceLevel.MEDIUM,
                ),
            )
        )

    return records


def analyze_page_interactions(
    page_url: str,
    route: str,
    html: str,
    browser: BrowserSession | None = None,
    extra_headers: dict[str, str] | None = None,
) -> list[InteractionRecord]:
    """Inspect interactive controls safely via Playwright, or static HTML fallback."""
    if browser is None or not browser.available:
        return _static_interactions_from_html(html, page_url, route)

    slug = url_to_slug(page_url)
    records: list[InteractionRecord] = []
    context = None
    try:
        context, page = browser.new_page(extra_headers=extra_headers)
        page.goto(page_url, wait_until="networkidle", timeout=browser.timeout_ms)
        page.wait_for_timeout(150)

        # 1. Inspect forms safely (never submit)
        forms_info = page.evaluate(
            """() => Array.from(document.querySelectorAll('form')).map((f, idx) => {
                const inputs = Array.from(f.querySelectorAll('input, select, textarea')).map(el => ({
                    name: el.getAttribute('name') || el.getAttribute('id') || el.tagName.toLowerCase(),
                    type: el.getAttribute('type') || el.tagName.toLowerCase(),
                    required: el.hasAttribute('required')
                }));
                return {
                    id: f.getAttribute('id') || `form-${idx+1}`,
                    label: f.getAttribute('aria-label') || f.getAttribute('id') || `Form ${idx+1}`,
                    action: f.getAttribute('action') || 'same_page',
                    inputs
                };
            })"""
        )
        for i, f in enumerate(forms_info, start=1):
            field_desc = ", ".join(
                f"{inp['name']}({inp['type']}{',required' if inp['required'] else ''})"
                for inp in f["inputs"][:8]
            )
            records.append(
                InteractionRecord(
                    id=f"{slug}-form-{i}",
                    element_name=f["label"],
                    element_type="form",
                    page=route,
                    trigger="submit (not executed for safety)",
                    observed_behavior=f"Inspected form with {len(f['inputs'])} fields: {field_desc}",
                    destination_or_state=f["action"],
                    verified=True,
                    safety_skipped=True,
                    evidence=Evidence(
                        source_url=page_url,
                        selector=f"#{f['id']}" if f.get("id") else "form",
                        discovery_method="browser_dom",
                        verification_status="inspected_without_submit",
                        confidence=ConfidenceLevel.HIGH,
                    ),
                )
            )

        # 2. Probe tabs ([role="tab"] or [data-tab])
        tabs = page.locator("[role='tab'], [data-tab]")
        tab_count = min(tabs.count(), 8)
        for i in range(tab_count):
            tab = tabs.nth(i)
            if not tab.is_visible():
                continue
            label = sanitize_untrusted_text(tab.inner_text(), 60) or f"Tab {i+1}"
            try:
                before_selected = tab.get_attribute("aria-selected")
                tab.click(timeout=2000)
                page.wait_for_timeout(80)
                after_selected = tab.get_attribute("aria-selected")
                target_id = tab.get_attribute("aria-controls") or tab.get_attribute("data-tab")
                records.append(
                    InteractionRecord(
                        id=f"{slug}-tab-{i+1}",
                        element_name=label,
                        element_type="tab",
                        page=route,
                        trigger="click",
                        observed_behavior=f"Tab clicked (aria-selected: {before_selected} -> {after_selected})",
                        destination_or_state=f"panel:{target_id}" if target_id else "tab_switched",
                        verified=True,
                        safety_skipped=False,
                        evidence=Evidence(
                            source_url=page_url,
                            selector=f"[role='tab']:nth-of-type({i+1})",
                            discovery_method="browser_interaction",
                            verification_status="verified",
                            confidence=ConfidenceLevel.HIGH,
                        ),
                    )
                )
            except Exception as exc:
                records.append(
                    InteractionRecord(
                        id=f"{slug}-tab-{i+1}",
                        element_name=label,
                        element_type="tab",
                        page=route,
                        trigger="click",
                        observed_behavior=f"Tab interaction failed: {exc}",
                        verified=False,
                        evidence=Evidence(
                            source_url=page_url,
                            selector="[role='tab']",
                            discovery_method="browser_interaction",
                            verification_status="failed",
                            confidence=ConfidenceLevel.LOW,
                        ),
                    )
                )

        # 3. Probe accordions (<details> or [aria-expanded])
        accordions = page.locator("details > summary, button[aria-expanded]")
        acc_count = min(accordions.count(), 8)
        for i in range(acc_count):
            acc = accordions.nth(i)
            if not acc.is_visible():
                continue
            label = sanitize_untrusted_text(acc.inner_text(), 60) or acc.get_attribute("aria-label") or f"Toggle {i+1}"
            safe, reason = is_safe_interactive_control("button", None, label)
            if not safe:
                records.append(
                    InteractionRecord(
                        id=f"{slug}-acc-{i+1}",
                        element_name=str(label),
                        element_type="accordion_or_toggle",
                        page=route,
                        trigger="click",
                        observed_behavior=reason or "Skipped for safety",
                        verified=False,
                        safety_skipped=True,
                        evidence=Evidence(
                            source_url=page_url,
                            selector="button[aria-expanded]",
                            discovery_method="browser_dom",
                            verification_status="safety_skipped",
                            confidence=ConfidenceLevel.MEDIUM,
                        ),
                    )
                )
                continue
            try:
                before_exp = acc.get_attribute("aria-expanded")
                acc.click(timeout=2000)
                page.wait_for_timeout(80)
                after_exp = acc.get_attribute("aria-expanded")
                records.append(
                    InteractionRecord(
                        id=f"{slug}-acc-{i+1}",
                        element_name=str(label),
                        element_type="accordion_or_toggle",
                        page=route,
                        trigger="click",
                        observed_behavior=f"Toggled disclosure/menu (aria-expanded: {before_exp} -> {after_exp})",
                        destination_or_state=f"expanded={after_exp}",
                        verified=True,
                        safety_skipped=False,
                        evidence=Evidence(
                            source_url=page_url,
                            selector="details > summary, button[aria-expanded]",
                            discovery_method="browser_interaction",
                            verification_status="verified",
                            confidence=ConfidenceLevel.HIGH,
                        ),
                    )
                )
            except Exception:
                pass

    except Exception:
        return _static_interactions_from_html(html, page_url, route)
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass

    # Merge any static-only buttons not already captured
    if not records:
        return _static_interactions_from_html(html, page_url, route)
    return records
