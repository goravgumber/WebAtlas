"""Redesign Intelligence, Output Generation, and Compare Reporting for WebAtlas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from webatlas.models import PageRecord, RouteRecord, WebsiteBlueprint
from webatlas.url_utils import url_to_slug


def generate_redesign_intelligence(blueprint: WebsiteBlueprint) -> dict[str, Any]:
    """Generate evidence-based redesign findings separated by verification status."""
    observed_facts: list[str] = []
    evidence_problems: list[str] = []
    suggested_improvements: list[str] = []
    unverified_assumptions: list[str] = []

    cov = blueprint.coverage
    observed_facts.append(
        f"Discovered {cov.discovered_urls} route entries; analyzed {cov.analyzed_pages} pages "
        f"(failed: {cov.failed_pages}, skipped: {cov.skipped_pages}, redirects: {cov.redirects}, duplicates: {cov.duplicates})."
    )
    if blueprint.design_system.get("measurement_method"):
        observed_facts.append(
            f"Design system extracted via {blueprint.design_system['measurement_method']}."
        )

    # Check broken routes
    broken = [r for r in blueprint.routes if r.discovery_status.value == "broken"]
    if broken:
        evidence_problems.append(
            f"Found {len(broken)} broken internal route(s): {', '.join(r.normalized_path for r in broken[:5])}."
        )
        suggested_improvements.append(
            "Fix or redirect broken internal routes before/during redesign to preserve link equity."
        )

    # Check orphan routes
    orphans = [r for r in blueprint.routes if r.discovery_status.value == "orphan"]
    if orphans:
        evidence_problems.append(
            f"Found {len(orphans)} orphan route(s) in sitemap with no inbound internal links: {', '.join(r.normalized_path for r in orphans[:5])}."
        )
        suggested_improvements.append(
            "Integrate orphan pages into primary/footer navigation or deprecate them intentionally."
        )

    # Check SEO & accessibility signals
    missing_h1 = [p.route for p in blueprint.pages if not p.seo.headings.h1]
    if missing_h1:
        evidence_problems.append(
            f"{len(missing_h1)} analyzed page(s) lack an H1 heading: {', '.join(missing_h1[:5])}."
        )
        suggested_improvements.append(
            "Ensure every redesigned page has a single, descriptive H1 establishing content hierarchy."
        )

    missing_alt_pages = [
        p.route
        for p in blueprint.pages
        if p.seo.image_alt_coverage.get("missing_alt", 0) > 0
    ]
    if missing_alt_pages:
        evidence_problems.append(
            f"Images missing alt attributes detected on {len(missing_alt_pages)} page(s): {', '.join(missing_alt_pages[:5])}."
        )
        suggested_improvements.append(
            "Audit and add meaningful alt text to all informative images in the redesigned build."
        )

    # Check responsive overflow
    overflows: list[str] = []
    for p in blueprint.pages:
        for vp_name, vp_res in p.viewports.items():
            if vp_res.horizontal_overflow:
                overflows.append(f"{p.route} ({vp_name})")
    if overflows:
        evidence_problems.append(
            f"Horizontal overflow detected on: {', '.join(overflows[:6])}."
        )
        suggested_improvements.append(
            "Enforce responsive container constraints and overflow-x checks at 390px and 768px."
        )

    # Check component consolidation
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

    if not blueprint.browser_available:
        unverified_assumptions.append(
            "Browser automation was unavailable; client-side rendered DOM, computed styles, "
            "and interactive state transitions could not be verified."
        )

    return {
        "observed_facts": observed_facts,
        "evidence_supported_problems": evidence_problems,
        "suggested_improvements": suggested_improvements,
        "unverified_assumptions": unverified_assumptions,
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
    for r in blueprint.routes:
        status = r.discovery_status.value
        title = f" — {r.title}" if r.title else ""
        sitemap_lines.append(f"- `{r.normalized_path}` [{status}]{title}")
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
                    "verified": i.verified,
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

    va_lines = [f"# Visual & Responsive Audit — {blueprint.target_url}", ""]
    for p in blueprint.pages:
        va_lines.append(f"## `{p.route}`")
        if not p.viewports:
            va_lines.append("- No viewport inspections recorded.")
        for vp_name, vp in p.viewports.items():
            va_lines.append(
                f"- **{vp_name}** ({vp.width}x{vp.height}): status=`{vp.status}`, "
                f"overflow=`{vp.horizontal_overflow}`, screenshot=`{vp.screenshot_path}`"
                + (f", error=`{vp.error}`" if vp.error else "")
            )
        va_lines.append("")
    (va_dir / "findings.md").write_text("\n".join(va_lines), encoding="utf-8")

    # Redesign docs
    redesign_dir = output_dir / "redesign"
    redesign_dir.mkdir(parents=True, exist_ok=True)
    intel = blueprint.redesign_intelligence

    brief_lines = [
        f"# Redesign Brief — {blueprint.target_url}",
        "",
        f"- **Mode:** `{blueprint.mode.value}`",
        f"- **Browser Available:** `{blueprint.browser_available}`",
        "",
        "## 1. Observed Facts",
        *[f"- {x}" for x in intel.get("observed_facts", ["None recorded."])],
        "",
        "## 2. Evidence-Supported Problems",
        *[f"- {x}" for x in (intel.get("evidence_supported_problems") or ["None detected."])],
        "",
        "## 3. Suggested Improvements",
        *[f"- {x}" for x in (intel.get("suggested_improvements") or ["None generated."])],
        "",
        "## 4. Unverified Assumptions & Limitations",
        *[f"- {x}" for x in (intel.get("unverified_assumptions") or ["None."])],
        *[f"- Limitation: {x}" for x in blueprint.limitations],
    ]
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
            f"- [{i.page}] **{i.element_name}** ({i.element_type}): {i.observed_behavior}"
            for i in blueprint.interactions
        ],
    ]
    (redesign_dir / "requirements.md").write_text(
        "\n".join(req_lines) + "\n", encoding="utf-8"
    )

    plan_lines = [
        f"# Redesign Implementation Plan — {blueprint.target_url}",
        "",
        "1. Establish design tokens from `components/design-system.json`.",
        "2. Build shared layout & components from `components/component-inventory.json`.",
        "3. Implement routes in `discovery/routes.json` and preserve navigation IA in `discovery/navigation-map.json`.",
        "4. Recreate page section hierarchies from `pages/*.json`.",
        "5. Implement and verify interactive behaviors in `functionality/interactions.json`.",
        "6. Validate responsive breakpoints (1440x900, 768x1024, 390x844) with zero horizontal overflow.",
    ]
    (redesign_dir / "implementation-plan.md").write_text(
        "\n".join(plan_lines) + "\n", encoding="utf-8"
    )

    # Overview
    cov = blueprint.coverage
    overview_lines = [
        f"# WebAtlas Overview — {blueprint.target_url}",
        "",
        f"- **Mode:** `{blueprint.mode.value}`",
        f"- **Generated At:** `{blueprint.generated_at}`",
        f"- **Discovered URLs:** {cov.discovered_urls}",
        f"- **Analyzed Pages:** {cov.analyzed_pages}",
        f"- **Failed Pages:** {cov.failed_pages}",
        f"- **Skipped Pages:** {cov.skipped_pages}",
        f"- **Redirects:** {cov.redirects}",
        f"- **Duplicates:** {cov.duplicates}",
        f"- **Inaccessible Routes:** {cov.inaccessible_routes}",
        f"- **Incomplete Pages:** {cov.incomplete_pages}",
        f"- **Viewports Inspected:** {', '.join(cov.viewports_inspected) or 'none'}",
        f"- **Viewport Failures:** {', '.join(cov.viewport_failures) or 'none'}",
        "",
        "## Limitations & Coverage Notes",
        *[f"- {lim}" for lim in (blueprint.limitations or ["No limitations reported."])],
    ]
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
