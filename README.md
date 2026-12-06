<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/webatlas-mark-light.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/brand/webatlas-mark.svg">
  <img src="assets/brand/webatlas-mark.svg" alt="WebAtlas logo" width="68" height="68">
</picture>

# WebAtlas

### Know the website. Before you rebuild it.

Turn any website into an evidence-backed blueprint for your coding agent.

[![WebAtlas CI](https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml/badge.svg)](https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-18181B?labelColor=0D9488)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/license-MIT-18181B?labelColor=0D9488)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-portable-18181B?labelColor=0D9488)](skills/webatlas/SKILL.md)

```text
/webatlas https://example.com
```

[See It in Action](#see-webatlas-in-action) &middot; [Workflow](#workflow) &middot; [Features](#features) &middot; [Quick Start](#installation--quick-start) &middot; [Agent Support](#agent-support) &middot; [Safety](#safety--credibility)

<br>

<img src="assets/readme/hero-blueprint-transform.svg" alt="WebAtlas transforms a live website into a validated Website Blueprint" width="900">

</div>

---

## See WebAtlas in Action

*Illustrative walkthrough from [`examples/sample-output/`](examples/sample-output/), generated from WebAtlas's local **Northstar Studio** test fixture (`http://127.0.0.1:50617/`).*

### 1. Agent & CLI Invocation

Invoke `/webatlas https://example.com` in your coding agent or run the CLI directly. WebAtlas crawls the site, captures screenshots, and validates every generated JSON artifact against Draft 2020-12 schemas.

<div align="center">
  <img src="assets/readme/terminal-webatlas-run.png" alt="Genuine WebAtlas CLI execution and schema validation output on the Northstar Studio test fixture" width="820">
</div>

<br>

<table>
<tr>
<td width="50%" valign="top">

### 2. Route Discovery
Maps `confirmed`, `redirected`, `orphan`, `broken`, and `query_variation` routes from `discovery/routes.json`.

```text
/                    [confirmed | landing_page]
├── /about           [confirmed | about_page]
├── /services        [confirmed | service_listing]
│   └── /design      [confirmed | service_detail]
├── /interactive     [confirmed | other]
├── /spa ──▶ /spa-child  [JS-rendered link]
├── /contact         [confirmed | contact_page]
├── /old-about       [redirected → /about]
├── /orphan          [orphan in sitemap.xml]
└── /broken-link     [broken HTTP 404]
```

</td>
<td width="50%" valign="top">

### 3. Page Intelligence
Extracts ordered sections, headings, CTAs, and page types into `pages/*.json`.

**Example: `/about` (`pages/about.json`)**

1. **Site Header & Navigation** (`header`)
2. **About & Company Story** (`about`)
3. **Mission & Vision** (`mission`)
4. **Team & Leadership** (`team`)
5. **Site Footer** (`footer`)

*Every section carries its DOM selector, discovery method, and screenshot reference.*

</td>
</tr>
</table>

### 4. Design System Extraction

Measures computed colors, typography, radii, and layout systems from headless Chromium (`components/design-system.json`), with static CSS fallback when browser automation is disabled.

<div align="center">
  <img src="assets/readme/design-tokens-preview.svg" alt="Extracted design tokens from the Northstar Studio test fixture" width="880">
</div>

### 5. Responsive Visual Audit

Captures full-page screenshots across **Desktop** (`1440×900`), **Tablet** (`768×1024`), and **Mobile** (`390×844`) viewports in `visual-audit/` and checks for horizontal overflow.

<table>
<tr>
<td align="center" width="46%" valign="top">
  <img src="examples/sample-output/visual-audit/desktop/home-desktop.png" alt="Northstar Studio desktop capture (1440x900)" width="380">
  <br><sub><b>Desktop</b> &middot; <code>1440×900</code> &middot; overflow: <code>false</code></sub>
</td>
<td align="center" width="30%" valign="top">
  <img src="examples/sample-output/visual-audit/tablet/home-tablet.png" alt="Northstar Studio tablet capture (768x1024)" width="220">
  <br><sub><b>Tablet</b> &middot; <code>768×1024</code> &middot; overflow: <code>false</code></sub>
</td>
<td align="center" width="24%" valign="top">
  <img src="examples/sample-output/visual-audit/mobile/home-mobile.png" alt="Northstar Studio mobile capture (390x844)" width="150">
  <br><sub><b>Mobile</b> &middot; <code>390×844</code> &middot; overflow: <code>false</code></sub>
</td>
</tr>
</table>

### 6. Website Blueprint & Redesign Brief

Separates **observed facts** from **unverified assumptions** and hands your agent a concrete plan in `redesign/redesign-brief.md` and `redesign/implementation-plan.md`.

```markdown
## 1. Observed Facts (Northstar Studio test fixture)
- Discovered 23 route entries; analyzed 10 pages (failed: 1, redirects: 1, duplicates: 1).
- Design system extracted via computed_style.

## 2. Evidence-Supported Problems
- Found 1 broken internal route(s): /broken-link.
- Found 1 orphan route(s) in sitemap with no inbound internal links: /orphan.

## 4. Unverified Assumptions & Limitations
- Components (Accordion, Button, NavigationMenu) appear across multiple pages,
  but underlying code reuse cannot be verified from rendered DOM alone.
```

---

## Workflow

<div align="center">
  <img src="assets/readme/workflow-diagram.svg" alt="WebAtlas 8-stage website intelligence workflow" width="900">
</div>

---

## Product Output

Every run produces a self-contained, schema-validated bundle in `webatlas-output/`:

```text
webatlas-output/
├── overview.md                   # Coverage summary, viewport status & limitations
├── website-blueprint.json        # Master Draft 2020-12 validated blueprint
├── discovery/                    # routes.json, sitemap.md, navigation-map.json, external-links.json
├── pages/                        # Ordered sections, SEO & accessibility per route
├── components/                   # component-inventory.json & design-system.json
├── functionality/                # interactions.json, forms.json & user-flows.json
├── visual-audit/                 # desktop/, tablet/, mobile/ PNGs & findings.md
└── redesign/                     # redesign-brief.md, requirements.md & implementation-plan.md
```

<details>
<summary>Inspect raw sample JSON excerpts (Northstar Studio test fixture)</summary>

**`components/design-system.json` (excerpt)**
```json
{
  "measurement_method": "computed_style",
  "colors": {
    "background_colors": ["rgb(255, 255, 255)"],
    "text_colors": ["rgb(31, 41, 55)"],
    "accent_and_cta_colors": ["rgb(240, 240, 240)", "rgb(37, 99, 235)"]
  },
  "radii": ["6px"],
  "layout": { "container_widths": ["1120px"], "grid_systems_detected": ["grid"] }
}
```

**`redesign/implementation-plan.md` (excerpt)**
1. Establish design tokens from `components/design-system.json`.
2. Build shared layout & components from `components/component-inventory.json`.
3. Implement routes in `discovery/routes.json` and preserve navigation IA in `discovery/navigation-map.json`.
4. Recreate page section hierarchies from `pages/*.json`.
5. Implement and verify interactive behaviors in `functionality/interactions.json`.
6. Validate responsive breakpoints (`1440x900`, `768x1024`, `390x844`) with zero horizontal overflow.

</details>

---

## Features

<table>
<tr>
<td width="50%" valign="top">

- **Route Discovery** — Combines `robots.txt`, `sitemap.xml`, HTML links, and browser-rendered DOM to classify confirmed, redirected, orphan, broken, and inferred routes.
- **Page & Section Extraction** — Splits each page into ordered semantic sections (Hero, About, Services, Pricing, FAQ, Contact, Footer) with DOM selectors and media metadata.
- **Navigation Mapping** — Reconstructs primary menus, dropdowns, footer links, breadcrumbs, and internal inbound/outbound link graphs.
- **Component Inventory** — Identifies recurring UI patterns (Header, Footer, Cards, Buttons, Forms, Accordions) and flags unverified code reuse honestly.
- **Interaction Inspection** — Safely probes tabs, accordions, and toggles while inspecting form field schemas without submitting real data.

</td>
<td width="50%" valign="top">

- **Design System Extraction** — Captures computed colors, font families, type hierarchy, radii, shadows, and container widths from rendered pages.
- **Responsive Visual Audit** — Captures desktop (`1440×900`), tablet (`768×1024`), and mobile (`390×844`) PNGs and detects horizontal overflow.
- **Accessibility Signals** — Checks `img[alt]`, button/link names, form labels, heading hierarchy, and sampled contrast/focus signals per page without claiming full WCAG compliance.
- **Website Blueprint Generation** — Outputs a unified, Draft 2020-12 schema-validated JSON blueprint ready for downstream agent consumption.
- **Redesign Planning** — Generates `redesign-brief.md`, `requirements.md`, and `implementation-plan.md` separating observed facts from assumptions.

</td>
</tr>
</table>

---

## Installation & Quick Start

Requires **Python 3.10+**.

<table>
<tr>
<td width="50%" valign="top">

**Windows PowerShell**
```powershell
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
python -m playwright install chromium
```

</td>
<td width="50%" valign="top">

**macOS / Linux**
```bash
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m playwright install chromium
```

</td>
</tr>
</table>

**Run WebAtlas:**

```bash
# 1. Via your coding agent (after installing the skill below)
/webatlas https://example.com

# 2. Or directly via the Python CLI
webatlas https://example.com --mode redesign --output-dir webatlas-output
python scripts/validate_output.py webatlas-output
```

<details>
<summary>Execution modes, CLI flags, and test commands</summary>

### Execution Modes

| Mode | Purpose |
|---|---|
| `quick` | Route discovery, navigation map, and page-type classification |
| `deep` | Full route discovery, ordered page sections, SEO, and responsive audit |
| `page` | Deep inspection of a single target URL (`max_depth=0`, `max_pages=1`) |
| `design` | Visual design system (`design-system.json`) and component inventory |
| `functional` | Safe interactive functionality mapping (`interactions.json`, `forms.json`) |
| `redesign` | Complete Website Blueprint (`redesign-brief.md`, `requirements.md`, `implementation-plan.md`) |
| `compare` | Compare original and redesigned websites (`compare-diff.json`) |

### Advanced CLI Options (`webatlas <url> [options]`)

| Option | Default | Description |
|---|---|---|
| `--mode` | `redesign` | `quick`, `deep`, `page`, `design`, `functional`, `redesign`, or `compare` |
| `--max-depth` | `3` | Maximum BFS crawl depth |
| `--max-pages` | `30` | Maximum pages to crawl |
| `--output-dir` | `webatlas-output` | Output directory path |
| `--allowed-domain` | `[]` | Additional allowed domain (repeatable) |
| `--exclude-pattern` | `[]` | Regex URL exclusion filter (repeatable) |
| `--allow-pattern` | `[]` | Regex URL allowlist filter (repeatable) |
| `--no-browser` | `false` | Disable Playwright and use static HTTP/HTML fallback |
| `--no-screenshots` | `false` | Skip desktop, tablet, and mobile PNG capture |
| `--ignore-robots` | `false` | Disable `robots.txt` filtering (use only with authorization) |
| `--compare-target` | `None` | Second URL for `compare` mode |
| `--rate-limit` | `0.25` | Delay in seconds between HTTP requests |
| `--timeout` | `15.0` | Request and browser navigation timeout in seconds |

### Running Tests Locally
```bash
pip install -e ".[dev]"
python skills/webatlas/scripts/validate_skill.py
python scripts/validate_output.py examples/sample-output
pytest -v
```

Automated CI runs on Python `3.10`, `3.11`, and `3.12` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

</details>

---

## Agent Support

Install the Python package (`pip install -e .`), then use WebAtlas directly or through an Agent Skills-compatible coding agent.

**Tested**
- **Python CLI (`webatlas`)** — Verified direct terminal execution (`webatlas https://example.com --mode redesign`).
- **Google Antigravity CLI (`/webatlas`)** — Verified end-to-end using the canonical [`skills/webatlas/`](skills/webatlas/) package.

**Portable Integration**
- **Agent Skills-compatible coding agents** — WebAtlas follows the portable Agent Skills folder structure with a canonical [`skills/webatlas/SKILL.md`](skills/webatlas/SKILL.md).
- Install the complete [`skills/webatlas/`](skills/webatlas/) package into your host agent's configured skills directory.
- Host-specific discovery, activation syntax, permissions, and execution behavior depend on the host agent. Individual third-party host runtimes are not claimed as verified without testing.

---

## Safety & Credibility

- **Access boundaries:** Never bypasses login walls, CAPTCHAs, paywalls, or anti-bot protections.
- **Non-destructive inspection:** Inspects forms without submitting real data and skips destructive controls (`delete`, `checkout`, `logout`).
- **`robots.txt` by default:** Respects `robots.txt` unless `--ignore-robots` is explicitly passed; redacts sensitive headers (`Authorization`, `Cookie`).
- **Honest verification labels:** Separates `confirmed` routes from `inferred` patterns, marks `--no-browser` runs as `estimated_from_css` / `unverified_static_only`, and flags repeated DOM patterns as `visually_similar_unverified`.

<details>
<summary>Additional methodological boundaries</summary>

- **Bounded crawls:** When `--max-pages` or `--max-depth` stops a crawl early, remaining queued URLs are marked `skipped` (`not_audited`) and are never treated as audited.
- **Blocked or inconclusive checks:** Overlays (such as cookie banners) that intercept pointer events are recorded as `blocked` testing limitations rather than broken controls, and `networkidle` timeout fallbacks are marked `inconclusive`.
- **Accessibility scope:** Automated checks (`img[alt]`, button/link names, form labels, heading structure, and sampled contrast/focus) highlight basic signals only and never establish complete WCAG compliance.

</details>

---

<div align="center">
  Created and maintained by <a href="https://github.com/goravgumber"><b>Gorav Gumber</b></a> &middot; Released under the <a href="LICENSE">MIT License</a>
</div>
