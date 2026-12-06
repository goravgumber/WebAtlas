"""Redesign Intelligence, Output Generation, and Compare Reporting for WebAtlas."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from webatlas.models import RouteRecord, WebsiteBlueprint
from webatlas.url_utils import url_to_slug

ACCESSIBILITY_DISCLAIMER = (
    "Automated accessibility checks cover basic structural and sampled computed-style signals only "
    "and never establish complete WCAG compliance."
)


def generate_redesign_intelligence(blueprint: WebsiteBlueprint) -> dict[str, Any]:
    """Generate evidence-based redesign findings separated by verification status."""
    observed_facts: list[str] = []
    evidence_problems: list[str] = []
    suggested_improvements: list[str] = []
    unverified_assumptions: list[str] = []
    prioritized_findings: list[dict[str, Any]] = []

    cov = blueprint.coverage
    observed_facts.append(
        f"Discovered {cov.discovered_urls} route entries; analyzed {cov.analyzed_pages} pages "
        f"(failed: {cov.failed_pages}, skipped: {cov.skipped_pages}, excluded: {cov.excluded_routes}, "
        f"inferred: {cov.inferred_routes}, inaccessible: {cov.inaccessible_routes}, "
        f"redirects: {cov.redirects}, duplicates: {cov.duplicates})."
    )
    if not cov.coverage_complete:
        observed_facts.append(
            f"Incomplete coverage: {cov.analyzed_pages} page(s) analyzed "
            f"(coverage_ratio={cov.coverage_ratio:.1%}); {cov.skipped_queued_urls} queued URL(s) "
            "were not audited."
        )
    if blueprint.design_system.get("measurement_method"):
        observed_facts.append(
            f"Design system extracted via {blueprint.design_system['measurement_method']}."
        )

    # Coverage gap finding
    if not cov.coverage_complete or cov.skipped_queued_urls > 0:
        rep_routes = [item["route"] for item in cov.representative_uninspected_pages]
        prioritized_findings.append(
            {
                "priority": "P1",
                "category": "coverage",
                "title": "Incomplete crawl coverage — uninspected templates/routes remain",
                "impact": (
                    "Design, content, and functional assumptions cannot be generalized to "
                    "uninspected URLs or templates without representative sampling."
                ),
                "evidence": (
                    f"Analyzed {cov.analyzed_pages} page(s); skipped {cov.skipped_pages} route(s) "
                    f"({cov.skipped_queued_urls} queued URL(s) stopped at max_pages)."
                ),
                "affected_pages": rep_routes[:10],
                "recommended_implementation": (
                    "Run targeted --mode page or scoped --allow-pattern crawls against the "
                    "representative uninspected routes listed in coverage_summary before finalizing scope."
                ),
                "verification_status": "verified_observation",
            }
        )

    # Check broken routes
    broken = [r for r in blueprint.routes if r.discovery_status.value == "broken"]
    if broken:
        paths = [r.normalized_path for r in broken]
        evidence_problems.append(
            f"Found {len(broken)} broken internal route(s): {', '.join(paths[:5])}."
        )
        suggested_improvements.append(
            "Fix or redirect broken internal routes before/during redesign to preserve link equity."
        )
        prioritized_findings.append(
            {
                "priority": "P0",
                "category": "information_architecture",
                "title": "Broken internal routes returning HTTP >= 400",
                "impact": "Breaks user navigation and erodes search equity.",
                "evidence": f"{len(broken)} broken route(s) observed.",
                "affected_pages": paths[:15],
                "recommended_implementation": "Restore missing pages or configure 301 redirects to canonical targets.",
                "verification_status": "verified_observation",
            }
        )

    # Check orphan routes
    orphans = [r for r in blueprint.routes if r.discovery_status.value == "orphan"]
    if orphans:
        paths = [r.normalized_path for r in orphans]
        evidence_problems.append(
            f"Found {len(orphans)} orphan route(s) in sitemap with no inbound internal links: {', '.join(paths[:5])}."
        )
        suggested_improvements.append(
            "Integrate orphan pages into primary/footer navigation or deprecate them intentionally."
        )
        prioritized_findings.append(
            {
                "priority": "P2",
                "category": "information_architecture",
                "title": "Sitemap orphan routes with zero inbound internal links",
                "impact": "Users cannot discover these pages through site navigation.",
                "evidence": f"{len(orphans)} route(s) present in sitemap.xml had 0 inbound internal links.",
                "affected_pages": paths[:15],
                "recommended_implementation": "Link relevant orphan pages from listing/hub pages or remove stale entries from sitemap.xml.",
                "verification_status": "verified_observation",
            }
        )

    # Accessibility aggregation across analyzed pages
    a11y_by_check: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in blueprint.pages:
        for issue in p.accessibility.get("issues", []):
            a11y_by_check[issue["check"]].append(issue)

    a11y_check_meta = {
        "image_alt_attribute": (
            "P1",
            "Images missing alt attributes",
            "Screen reader users miss image context and decorative/informative intent is ambiguous.",
            "Add meaningful alt text to informative images and explicit alt=\"\" to decorative images.",
        ),
        "form_control_label": (
            "P1",
            "Form controls missing explicit labels",
            "Assistive technologies cannot reliably announce field purpose.",
            "Associate every <input>, <select>, and <textarea> with a visible <label for=...> or aria-label.",
        ),
        "accessible_button_name": (
            "P1",
            "Buttons lacking accessible names",
            "Icon-only or empty buttons are announced without purpose to screen readers.",
            "Add visible text, aria-label, or visually-hidden text inside every button.",
        ),
        "accessible_link_name": (
            "P2",
            "Links lacking accessible names",
            "Empty or icon-only links obscure navigation destinations.",
            "Provide descriptive link text or aria-label on all <a> elements.",
        ),
        "heading_hierarchy": (
            "P2",
            "Heading hierarchy issues (missing/multiple H1 or skipped levels)",
            "Weakens document outline for assistive technology and SEO.",
            "Use one H1 per page and maintain sequential H1 -> H2 -> H3 nesting.",
        ),
        "text_contrast": (
            "P2",
            "Low estimated text contrast on sampled elements",
            "Reduces legibility for low-vision users and in bright environments.",
            "Adjust foreground/background token pairs to meet >= 4.5:1 (normal) or >= 3:1 (large text).",
        ),
        "keyboard_focus_indicator": (
            "P2",
            "Missing visible focus indicator on sampled controls",
            "Keyboard-only users lose track of focus position.",
            "Apply consistent :focus-visible outlines (e.g. 2px solid with offset) across all interactive controls.",
        ),
        "positive_tabindex": (
            "P3",
            "Positive tabindex > 0 overrides natural tab order",
            "Creates unpredictable keyboard navigation order.",
            "Remove positive tabindex values and rely on DOM order with tabindex=\"0\" or \"-1\".",
        ),
    }

    for check_name, items in a11y_by_check.items():
        prio, title, impact, rec = a11y_check_meta.get(
            check_name,
            ("P2", check_name, "Accessibility barrier detected.", "Remediate affected elements."),
        )
        affected = sorted({it["route"] for it in items})
        total_count = sum(int(it.get("count", 1)) for it in items)
        unique_ev: list[str] = []
        seen_ev: set[str] = set()
        for it in items:
            for ev in it.get("evidence") or []:
                ev_str = json.dumps(ev, sort_keys=True) if isinstance(ev, dict) else str(ev)
                if ev_str not in seen_ev:
                    seen_ev.add(ev_str)
                    unique_ev.append(ev_str)
        evidence_str = (
            f"{total_count} occurrence(s) across {len(affected)} page(s) "
            f"({len(unique_ev)} unique pattern(s): {', '.join(unique_ev[:4])})."
        )
        prioritized_findings.append(
            {
                "priority": prio,
                "category": "accessibility",
                "title": title,
                "impact": impact,
                "evidence": evidence_str,
                "affected_pages": affected[:15],
                "recommended_implementation": rec,
                "verification_status": "verified_observation",
            }
        )
        evidence_problems.append(f"{title} on {len(affected)} page(s): {', '.join(affected[:5])}.")
        suggested_improvements.append(rec)

    # Check responsive overflow vs inconclusive timeouts
    overflows: list[str] = []
    inconclusive_vps: list[str] = []
    for p in blueprint.pages:
        for vp_name, vp_res in p.viewports.items():
            if vp_res.horizontal_overflow:
                overflows.append(f"{p.route} ({vp_name}: {vp_res.scroll_width}px > {vp_res.inner_width}px)")
            elif vp_res.status == "inconclusive":
                inconclusive_vps.append(f"{p.route} ({vp_name})")

    if overflows:
        evidence_problems.append(f"Horizontal overflow detected on: {', '.join(overflows[:6])}.")
        suggested_improvements.append(
            "Enforce responsive container constraints and overflow-x checks at 390px and 768px."
        )
        prioritized_findings.append(
            {
                "priority": "P1",
                "category": "responsive",
                "title": "Horizontal overflow at mobile/tablet/desktop viewports",
                "impact": "Causes unintended horizontal scrolling and clipped content.",
                "evidence": f"{len(overflows)} viewport check(s) exceeded innerWidth: {', '.join(overflows[:4])}",
                "affected_pages": sorted({o.split(" (", 1)[0] for o in overflows})[:15],
                "recommended_implementation": "Fix wide fixed-width elements, long unbreakable strings, or negative-margin wrappers.",
                "verification_status": "verified_observation",
            }
        )

    if inconclusive_vps:
        prioritized_findings.append(
            {
                "priority": "P2",
                "category": "responsive",
                "title": "Inconclusive viewport inspections due to networkidle timeout",
                "impact": "Layout stability could not be fully confirmed after networkidle timeout; fallback DOM capture was used.",
                "evidence": f"{len(inconclusive_vps)} viewport check(s) required domcontentloaded fallback.",
                "affected_pages": sorted({v.split(" (", 1)[0] for v in inconclusive_vps})[:15],
                "recommended_implementation": "Re-verify these routes with higher --timeout or inspect captured fallback screenshots manually.",
                "verification_status": "partial_or_blocked",
            }
        )

    # Check interactions: verified vs failed vs blocked
    failed_ints = [i for i in blueprint.interactions if i.status == "failed"]
    blocked_ints = [i for i in blueprint.interactions if i.status == "blocked"]
    if failed_ints:
        affected = sorted({i.page for i in failed_ints})
        prioritized_findings.append(
            {
                "priority": "P1",
                "category": "interactions",
                "title": "Interactive control failures during browser testing",
                "impact": "Users may be unable to switch tabs or toggle disclosures.",
                "evidence": f"{len(failed_ints)} control(s) failed interaction checks.",
                "affected_pages": affected[:15],
                "recommended_implementation": "Inspect event handlers and ARIA state updates on failing controls.",
                "verification_status": "verified_observation",
            }
        )
    if blocked_ints:
        affected = sorted({i.page for i in blocked_ints})
        prioritized_findings.append(
            {
                "priority": "P2",
                "category": "interactions",
                "title": "Interaction testing blocked by overlay/cookie consent banner",
                "impact": "Testing limitation: underlying controls (e.g. tabs) could not be pointer-clicked while modal/consent overlay was active.",
                "evidence": f"{len(blocked_ints)} control(s) blocked by overlay across {len(affected)} page(s).",
                "affected_pages": affected[:15],
                "recommended_implementation": "Dismiss or test past the consent banner in manual QA to verify underlying tab/toggle behavior.",
                "verification_status": "partial_or_blocked",
            }
        )

    # Check component consolidation (unverified reuse)
    unverified_reuse = [
        c["component"]
        for c in blueprint.component_inventory.get("components", [])
        if c.get("reuse_status") == "visually_similar_unverified"
    ]
    if unverified_reuse:
        unverified_assumptions.append(
            f"Components ({', '.join(unverified_reuse)}) appear across multiple pages, "
            "but underlying code reuse cannot be verified from rendered DOM alone."
        )
        suggested_improvements.append(
            f"Consolidate repeated UI patterns ({', '.join(unverified_reuse[:6])}) into a shared component library."
        )
        prioritized_findings.append(
            {
                "priority": "P3",
                "category": "design_system",
                "title": "Repeated UI patterns detected without verified shared code",
                "impact": "Potential styling drift and duplicated maintenance across templates.",
                "evidence": f"Components appearing on >=2 pages: {', '.join(unverified_reuse[:8])}.",
                "affected_pages": [p.route for p in blueprint.pages[:10]],
                "recommended_implementation": "Consolidate repeated UI patterns into a shared component library backed by design tokens.",
                "verification_status": "inferred",
            }
        )

    if not blueprint.browser_available:
        unverified_assumptions.append(
            "Browser automation was unavailable; client-side rendered DOM, computed styles, "
            "contrast/focus checks, and interactive state transitions could not be verified."
        )

    unverified_assumptions.append(ACCESSIBILITY_DISCLAIMER)

    prio_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    prioritized_findings.sort(key=lambda f: prio_order.get(f["priority"], 9))

    return {
        "coverage_summary": {
            "coverage_complete": cov.coverage_complete,
            "coverage_ratio": cov.coverage_ratio,
            "discovered_urls": cov.discovered_urls,
            "analyzed_pages": cov.analyzed_pages,
            "skipped_pages": cov.skipped_pages,
            "skipped_queued_urls": cov.skipped_queued_urls,
            "excluded_routes": cov.excluded_routes,
            "inferred_routes": cov.inferred_routes,
            "inaccessible_routes": cov.inaccessible_routes,
            "failed_pages": cov.failed_pages,
            "by_page_type": cov.by_page_type,
            "by_template": cov.by_template,
            "representative_uninspected_pages": cov.representative_uninspected_pages,
        },
        "observed_facts": observed_facts,
        "evidence_supported_problems": evidence_problems,
        "suggested_improvements": suggested_improvements,
        "unverified_assumptions": unverified_assumptions,
        "prioritized_findings": prioritized_findings,
        "accessibility_disclaimer": ACCESSIBILITY_DISCLAIMER,
    }


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def write_output_bundle(
    blueprint: WebsiteBlueprint,
    output_dir: Path,
    external_links: list[dict[str, str]] | None = None,
) -> None:
    """Write the complete WebAtlas output directory structure."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Root blueprint
    _write_json(output_dir / "website-blueprint.json", blueprint.model_dump(mode="json"))

    # Discovery
    _write_json(
        output_dir / "discovery" / "routes.json",
        [r.model_dump(mode="json") for r in blueprint.routes],
    )
    _write_json(output_dir / "discovery" / "navigation-map.json", blueprint.navigation_map)
    _write_json(output_dir / "discovery" / "external-links.json", external_links or [])

    sitemap_lines = [f"# Sitemap — {blueprint.target_url}", ""]
    if not blueprint.coverage.coverage_complete:
        sitemap_lines.append(
            f"> **Incomplete Coverage:** {blueprint.coverage.analyzed_pages} page(s) analyzed; "
            f"{blueprint.coverage.skipped_pages} route(s) skipped/not audited."
        )
        sitemap_lines.append("")
    for r in blueprint.routes:
        status = r.discovery_status.value
        audit_tag = "analyzed" if r.analyzed else "not_audited"
        pt = r.page_type or "other"
        tpl = r.template or r.normalized_path
        title = f" — {r.title}" if r.title else ""
        sitemap_lines.append(
            f"- `{r.normalized_path}` [{status} | {audit_tag} | type={pt} | template={tpl}]{title}"
        )
    (output_dir / "discovery" / "sitemap.md").write_text(
        "\n".join(sitemap_lines) + "\n", encoding="utf-8"
    )

    # Pages
    pages_dir = output_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    for page in blueprint.pages:
        slug = url_to_slug(page.url)
        _write_json(pages_dir / f"{slug}.json", page.model_dump(mode="json"))

    # Components & Design System
    _write_json(
        output_dir / "components" / "component-inventory.json",
        blueprint.component_inventory,
    )
    _write_json(output_dir / "components" / "design-system.json", blueprint.design_system)

    # Functionality
    _write_json(
        output_dir / "functionality" / "interactions.json",
        [i.model_dump(mode="json") for i in blueprint.interactions],
    )
    forms = [i.model_dump(mode="json") for i in blueprint.interactions if i.element_type == "form"]
    _write_json(output_dir / "functionality" / "forms.json", forms)
    _write_json(
        output_dir / "functionality" / "user-flows.json",
        {
            "navigation_flows": blueprint.navigation_map.get("primary_navigation", []),
            "interactive_transitions": [
                {
                    "page": i.page,
                    "element": i.element_name,
                    "trigger": i.trigger,
                    "result": i.destination_or_state,
                    "status": i.status,
                    "verified": i.verified,
                    "blocker": i.blocker,
                    "keyboard_tested": i.keyboard_tested,
                    "keyboard_result": i.keyboard_result,
                }
                for i in blueprint.interactions
                if not i.safety_skipped
            ],
        },
    )

    # Visual audit findings
    va_dir = output_dir / "visual-audit"
    for vp_name in ("desktop", "tablet", "mobile"):
        (va_dir / vp_name).mkdir(parents=True, exist_ok=True)

    overflow_failures = [
        f"{p.route}:{vp_name}"
        for p in blueprint.pages
        for vp_name, vp in p.viewports.items()
        if vp.horizontal_overflow
    ]
    inconclusive_checks = [
        f"{p.route}:{vp_name}"
        for p in blueprint.pages
        for vp_name, vp in p.viewports.items()
        if vp.status == "inconclusive"
    ]
    va_lines = [
        f"# Visual & Responsive Audit — {blueprint.target_url}",
        "",
        f"- **Layout Overflow Failures:** {len(overflow_failures)}",
        f"- **Inconclusive / Timeout Fallback Checks:** {len(inconclusive_checks)}",
        "",
    ]
    for p in blueprint.pages:
        va_lines.append(f"## `{p.route}`")
        if not p.viewports:
            va_lines.append("- No viewport inspections recorded.")
        for vp_name, vp in p.viewports.items():
            va_lines.append(
                f"- **{vp_name}** ({vp.width}x{vp.height}): status=`{vp.status}`, "
                f"overflow=`{vp.horizontal_overflow}`, fallback=`{vp.readiness_fallback_used}`, "
                f"screenshot=`{vp.screenshot_path}`"
                + (f", category=`{vp.failure_category}`" if vp.failure_category else "")
                + (f", error=`{vp.error}`" if vp.error else "")
            )
        va_lines.append("")
    (va_dir / "findings.md").write_text("\n".join(va_lines), encoding="utf-8")

    # Redesign docs
    redesign_dir = output_dir / "redesign"
    redesign_dir.mkdir(parents=True, exist_ok=True)
    intel = blueprint.redesign_intelligence
    cov = blueprint.coverage

    brief_lines = [
        f"# Redesign Brief — {blueprint.target_url}",
        "",
        f"- **Mode:** `{blueprint.mode.value}`",
        f"- **Browser Available:** `{blueprint.browser_available}`",
        "",
        "## 1. Coverage Summary & Testing Limitations",
        f"- **Coverage Complete:** `{cov.coverage_complete}` (`{cov.coverage_ratio:.1%}` of crawlable discovered routes analyzed)",
        f"- **Route Counts:** discovered={cov.discovered_urls}, analyzed={cov.analyzed_pages}, "
        f"skipped={cov.skipped_pages} (queued_skipped={cov.skipped_queued_urls}), "
        f"excluded={cov.excluded_routes}, inferred={cov.inferred_routes}, "
        f"inaccessible={cov.inaccessible_routes}, broken={cov.failed_pages}, "
        f"redirects={cov.redirects}, duplicates={cov.duplicates}",
        f"- **Accessibility Scope:** {ACCESSIBILITY_DISCLAIMER}",
    ]
    if cov.by_page_type:
        brief_lines.append("- **Coverage by Page Type:**")
        for pt, counts in sorted(cov.by_page_type.items()):
            brief_lines.append(
                f"  - `{pt}`: discovered={counts['discovered']}, analyzed={counts['analyzed']}, skipped={counts['skipped']}"
            )
    if cov.representative_uninspected_pages:
        brief_lines.append("- **Representative Uninspected Pages Needing Inspection:**")
        for rep in cov.representative_uninspected_pages[:10]:
            brief_lines.append(
                f"  - `{rep['route']}` (`{rep['page_type']}`, template=`{rep['template']}`) — {rep['reason']}"
            )
    for lim in blueprint.limitations:
        brief_lines.append(f"- **Testing Limitation:** {lim}")

    brief_lines.extend(
        [
            "",
            "## 2. Verified Observations",
            *[f"- {x}" for x in (intel.get("observed_facts") or ["None recorded."])],
            "",
            "## 3. Prioritized Findings",
        ]
    )
    findings = intel.get("prioritized_findings") or []
    if not findings:
        brief_lines.append("- No issues detected within the inspected scope.")
    else:
        for idx, f in enumerate(findings, start=1):
            affected_str = ", ".join(f"`{a}`" for a in f.get("affected_pages", [])[:8]) or "n/a"
            brief_lines.extend(
                [
                    f"### {idx}. [{f['priority']}] {f['title']}",
                    f"- **Category:** `{f['category']}` (`{f['verification_status']}`)",
                    f"- **Impact:** {f['impact']}",
                    f"- **Evidence:** {f['evidence']}",
                    f"- **Affected Pages:** {affected_str}",
                    f"- **Recommended Implementation:** {f['recommended_implementation']}",
                    "",
                ]
            )

    brief_lines.extend(
        [
            "## 4. Inferences & Unverified Assumptions",
            *[f"- {x}" for x in (intel.get("unverified_assumptions") or ["None."])],
        ]
    )
    (redesign_dir / "redesign-brief.md").write_text(
        "\n".join(brief_lines) + "\n", encoding="utf-8"
    )

    req_lines = [
        f"# Functional & Structural Requirements — {blueprint.target_url}",
        "",
        "## Pages to Preserve or Migrate",
        *[f"- `{p.route}` (`{p.page_type}`) — {len(p.sections)} section(s)" for p in blueprint.pages],
        "",
        "## Interactive Behaviors to Preserve",
        *[
            f"- [{i.page}] **{i.element_name}** ({i.element_type}, status=`{i.status}`): {i.observed_behavior}"
            for i in blueprint.interactions
        ],
    ]
    (redesign_dir / "requirements.md").write_text(
        "\n".join(req_lines) + "\n", encoding="utf-8"
    )

    plan_lines = [
        f"# Redesign Implementation Plan — {blueprint.target_url}",
        "",
        "## Coverage & Verification Gate",
        f"- Current crawl coverage: `{cov.analyzed_pages}` analyzed / `{cov.discovered_urls}` discovered "
        f"(complete=`{cov.coverage_complete}`). Uninspected routes are NOT treated as audited.",
        "",
        "## Prioritized Workstreams",
    ]
    if findings:
        for idx, f in enumerate(findings, start=1):
            plan_lines.append(
                f"{idx}. **[{f['priority']}] {f['title']}** — {f['recommended_implementation']}"
            )
    else:
        plan_lines.extend(
            [
                "1. Establish design tokens from `components/design-system.json`.",
                "2. Build shared layout & components from `components/component-inventory.json`.",
                "3. Implement routes in `discovery/routes.json` and preserve navigation IA in `discovery/navigation-map.json`.",
                "4. Recreate page section hierarchies from `pages/*.json`.",
                "5. Implement and verify interactive behaviors in `functionality/interactions.json`.",
                "6. Validate responsive breakpoints (1440x900, 768x1024, 390x844) with zero horizontal overflow.",
            ]
        )
    plan_lines.extend(
        [
            "",
            "## Baseline Engineering Checklist",
            "- Establish design tokens from `components/design-system.json` (with confidence & evidence).",
            "- Consolidate repeated components from `components/component-inventory.json`.",
            "- Re-verify any `blocked` interactions and `inconclusive` viewports in manual QA.",
            "- Validate responsive breakpoints (1440x900, 768x1024, 390x844) with zero horizontal overflow.",
        ]
    )
    (redesign_dir / "implementation-plan.md").write_text(
        "\n".join(plan_lines) + "\n", encoding="utf-8"
    )

    # Overview
    overview_lines = [
        f"# WebAtlas Overview — {blueprint.target_url}",
        "",
    ]
    if not cov.coverage_complete:
        overview_lines.extend(
            [
                f"> **Incomplete coverage:** {cov.analyzed_pages} page(s) analyzed "
                f"({cov.coverage_ratio:.1%} of crawlable discovered routes); "
                f"{cov.skipped_pages} route(s) skipped/not audited.",
                "",
            ]
        )
    overview_lines.extend([
        f"- **Mode:** `{blueprint.mode.value}`",
        f"- **Generated At:** `{blueprint.generated_at}`",
        f"- **Coverage Complete:** `{cov.coverage_complete}` (`{cov.coverage_ratio:.1%}`)",
        f"- **Discovered URLs:** {cov.discovered_urls}",
        f"- **Analyzed Pages:** {cov.analyzed_pages}",
        f"- **Failed Pages (Broken):** {cov.failed_pages}",
        f"- **Skipped Pages / Routes:** {cov.skipped_pages} (queued skipped: {cov.skipped_queued_urls})",
        f"- **Excluded Routes:** {cov.excluded_routes}",
        f"- **Inferred Route Patterns:** {cov.inferred_routes}",
        f"- **Redirects:** {cov.redirects}",
        f"- **Duplicates:** {cov.duplicates}",
        f"- **Inaccessible Routes:** {cov.inaccessible_routes}",
        f"- **Incomplete Pages:** {cov.incomplete_pages}",
        f"- **Viewports Inspected:** {', '.join(cov.viewports_inspected) or 'none'}",
        f"- **Viewport Failures / Inconclusive:** {', '.join(cov.viewport_failures) or 'none'}",
        "",
        "## Coverage by Page Type",
        *[
            f"- `{pt}`: discovered={c['discovered']}, analyzed={c['analyzed']}, skipped={c['skipped']}"
            for pt, c in sorted(cov.by_page_type.items())
        ],
        "",
        "## Limitations & Coverage Notes",
        *[f"- {lim}" for lim in (blueprint.limitations or ["No limitations reported."])],
    ])
    (output_dir / "overview.md").write_text(
        "\n".join(overview_lines) + "\n", encoding="utf-8"
    )


def compare_blueprints(
    original: WebsiteBlueprint, redesigned: WebsiteBlueprint
) -> dict[str, Any]:
    """Compare two WebsiteBlueprints (original vs redesigned) and return structured diff."""
    orig_paths = {r.normalized_path for r in original.routes}
    new_paths = {r.normalized_path for r in redesigned.routes}

    orig_pages = {p.route: p for p in original.pages}
    new_pages = {p.route: p for p in redesigned.pages}

    section_diffs: list[dict[str, Any]] = []
    for route in sorted(set(orig_pages) & set(new_pages)):
        o_secs = [s.section_type for s in orig_pages[route].sections]
        n_secs = [s.section_type for s in new_pages[route].sections]
        if o_secs != n_secs:
            section_diffs.append(
                {
                    "route": route,
                    "original_sections": o_secs,
                    "redesigned_sections": n_secs,
                }
            )

    return {
        "original_url": original.target_url,
        "redesigned_url": redesigned.target_url,
        "missing_routes_in_redesign": sorted(orig_paths - new_paths),
        "added_routes_in_redesign": sorted(new_paths - orig_paths),
        "section_differences": section_diffs,
        "original_interactions_count": len(original.interactions),
        "redesigned_interactions_count": len(redesigned.interactions),
    }
