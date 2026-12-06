<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/webatlas-mark-light.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/brand/webatlas-mark.svg">
  <img src="assets/brand/webatlas-mark.svg" alt="WebAtlas logo" width="72" height="72">
</picture>

<h1>WebAtlas</h1>

<p><strong>Understand any website before you redesign it.</strong></p>

<p>
  WebAtlas helps coding agents reverse-engineer existing websites by discovering routes, extracting page sections, mapping components and interactions, and generating evidence-backed redesign blueprints.
</p>

<p>
  <a href="https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml"><img src="https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml/badge.svg" alt="WebAtlas CI"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-18181B?labelColor=0D9488" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-18181B?labelColor=0D9488" alt="MIT License"></a>
</p>

<p>
  <a href="#installation">Installation</a> &middot;
  <a href="#execution-modes">Execution Modes</a> &middot;
  <a href="#see-webatlas-in-action">See WebAtlas in Action</a> &middot;
  <a href="#configuration-and-cli">CLI Reference</a> &middot;
  <a href="SKILL.md">Agent Skill Entry (SKILL.md)</a>
</p>

</div>

---

## The Problem

Redesigning an existing website without structured reconnaissance leads to avoidable regressions:

- **Missing routes:** Hidden, paginated, or client-rendered pages get left behind during migration.
- **Forgotten sections:** Page-level content blocks are overlooked or reordered inconsistently.
- **Lost interactions:** Tabs, accordions, disclosures, and form validation rules break silently.
- **Inconsistent components:** Repeated UI patterns are rebuilt ad hoc instead of consolidated.
- **Broken responsive behavior:** Tablet and mobile overflow or navigation regressions go unnoticed until late QA.
- **Incomplete functionality preservation:** Coding agents guess at existing behavior instead of working from verified evidence.

---

## What WebAtlas Does

| Capability | Description |
|---|---|
| **Route Discovery** | Combines `robots.txt`, `sitemap.xml` / sitemap indexes, static HTML links, and Playwright-rendered DOM links; classifies `confirmed`, `inferred`, `redirected`, `duplicate`, `broken`, `inaccessible`, `orphan`, `query_variation`, and `anchor` routes. |
| **Page Section Extraction** | Extracts ordered page sections (`header`, `hero`, `about`, `features`, `services`, `pricing`, `faq`, `contact`, `footer`, plus descriptive names for custom blocks) with headings, media, CTAs, and DOM evidence. |
| **Navigation Mapping** | Reconstructs primary, dropdown, and footer navigation, breadcrumbs, inbound/outbound link graphs, and orphan pages. |
| **Component Inventory** | Inventories UI patterns across pages, distinguishing `confirmed_structural_landmark_reuse` from `visually_similar_unverified` occurrences. |
| **Interactive Functionality Analysis** | Safely probes tabs, accordions, and toggles via Playwright and inspects form fields/validation attributes without submitting forms. |
| **Design System Extraction** | Extracts computed colors, typography, font weights, radii, shadows, container widths, and grid/flex patterns via `getComputedStyle` (with static CSS fallback). |
| **Responsive Analysis** | Audits `desktop` (`1440x900`), `tablet` (`768x1024`), and `mobile` (`390x844`) viewports for horizontal overflow, hidden sections, and mobile navigation controls. |
| **SEO & Content Extraction** | Extracts titles, meta descriptions, canonical URLs, `H1`–`H3` hierarchy, Open Graph tags, JSON-LD structured data, and image `alt` coverage. |
| **Redesign Intelligence** | Separates findings into *Observed Facts*, *Evidence-Supported Problems*, *Suggested Improvements*, and *Unverified Assumptions*. |
| **Evidence & Coverage Reporting** | Records discovery methods, verification status, confidence levels, and explicit crawl/viewport failures in `overview.md`. |

---

## How It Works

WebAtlas does not provide a hosted website or graphical dashboard. It is a **coding-agent skill** composed of [`SKILL.md`](SKILL.md), Python CLI scripts, Playwright browser automation, structured JSON outputs, Markdown reports, evidence/screenshot artifacts, and a redesign-ready **Website Blueprint**.

```mermaid
flowchart TD
    A["Developer"] --> B["Codex / Claude Code"]
    B --> C["WebAtlas Skill (SKILL.md + Python CLI)"]
    C --> D["Website Discovery &amp; Analysis<br/>Routes · Sections · Components · Interactions · Design System"]
    D --> E["Website Blueprint<br/>Schema-validated JSON + Redesign Brief &amp; Plan"]
    E --> F["Redesign Implementation<br/>Rebuilt with full structural &amp; functional parity"]
```

---

## See WebAtlas in Action

WebAtlas runs from a terminal or coding-agent session. Below is the end-to-end terminal workflow executed against the local fictional showcase target ([`examples/showcase-site/`](examples/showcase-site/)).

### 1. Invoke the Skill Through a Coding Agent

```text
Use WebAtlas to analyze a website in redesign mode. Discover routes, extract every page's sections,
identify shared components, inspect functionality and generate a complete Website Blueprint.
```

### 2. Execute Website Reconnaissance

```powershell
PS> python scripts/crawl_website.py http://127.0.0.1:8000 --mode redesign --max-depth 2 --max-pages 10 --output-dir showcase-blueprint
WebAtlas complete (redesign): 4 routes, 4 pages analyzed -> showcase-blueprint
```

### 3. Inspect the Generated Website Blueprint

```powershell
PS> python -c "
import json
from pathlib import Path
bp = json.loads(Path('showcase-blueprint/website-blueprint.json').read_text())
print('Pages:', [(p['route'], p['page_type'], len(p['sections'])) for p in bp['pages']])
for p in bp['pages']:
    print(f\"  {p['route']}: {[s['section_type'] for s in p['sections']]}\")
print('Components:', [c['component'] for c in bp['component_inventory']['components']])
print('Design method:', bp['design_system'].get('measurement_method'))
print('Interactions:', len(bp['interactions']))
"
Pages: [('/', 'landing_page', 5), ('/about.html', 'about_page', 5), ('/services.html', 'service_listing', 5), ('/contact.html', 'contact_page', 3)]
  /: ['header', 'hero', 'features', 'statistics', 'footer']
  /about.html: ['header', 'hero', 'mission', 'team', 'footer']
  /services.html: ['header', 'hero', 'services', 'faq', 'footer']
  /contact.html: ['header', 'hero', 'footer']
Components: ['Accordion', 'Button', 'Card', 'Form', 'MainFooter', 'MainHeader', 'NavigationMenu']
Design method: computed_style
Interactions: 4
```

### 4. Validate the Generated Artifacts

```powershell
PS> python scripts/validate_output.py showcase-blueprint
OK   showcase-blueprint\website-blueprint.json
OK   showcase-blueprint\discovery\routes.json
OK   showcase-blueprint\pages\about-html.json
OK   showcase-blueprint\pages\contact-html.json
OK   showcase-blueprint\pages\home.json
OK   showcase-blueprint\pages\services-html.json
OK   showcase-blueprint\functionality\interactions.json
```

---

## Route Discovery Example

*Illustrative route hierarchy reconstructed from internal navigation, sitemaps, and nested paths:*

```text
Home (/)
├── About (/about)
├── Services (/services)
│   ├── Development (/services/development)
│   └── Consulting (/services/consulting)
├── Pricing (/pricing)
├── Blog (/blog)
└── Contact (/contact)
```

---

## Page Section Extraction Example

*Illustrative About-page section hierarchy showing how WebAtlas preserves DOM order (section types vary by target website and are never treated as universally mandatory):*

1. **Header** — Primary site navigation and brand link
2. **Hero** — Page headline and introductory value proposition
3. **Company Introduction** — Background and founding overview
4. **Mission & Vision** — Core principles and engineering goals
5. **Team** — Leadership cards and roles
6. **Testimonials** — Customer quotes (when present on the target page)
7. **Final CTA** — Primary conversion action (when present)
8. **Footer** — Secondary links and legal metadata

---

## Website Blueprint

WebAtlas writes a schema-validated blueprint bundle including:

- `discovery/routes.json` &amp; `discovery/navigation-map.json`
- `pages/*.json`
- `components/component-inventory.json` &amp; `components/design-system.json`
- `functionality/interactions.json`
- `website-blueprint.json`
- `redesign/redesign-brief.md`, `redesign/requirements.md`, and `redesign/implementation-plan.md`

Genuine excerpt from [`examples/sample-output/pages/about.json`](examples/sample-output/pages/about.json):

```json
{
  "id": "page-about",
  "route": "/about",
  "page_type": "about_page",
  "title": "About Northstar Studio",
  "discovery_status": "confirmed",
  "analysis_status": "complete",
  "sections": [
    {
      "id": "about-about-2",
      "name": "About & Company Story",
      "section_type": "about",
      "order": 2,
      "purpose": "Explain company background, story, or identity",
      "heading": "About Northstar Studio",
      "evidence": {
        "selector": "#about-intro",
        "discovery_method": "browser_dom",
        "verification_status": "observed",
        "confidence": "high"
      }
    }
  ]
}
```

---

## Execution Modes

| Mode | Purpose |
|---|---|
| `quick` | Route discovery, navigation map, and page-type classification |
| `deep` | Comprehensive page, section, SEO, and responsive viewport analysis |
| `page` | Deep inspection of a single target URL (`max_depth=0`, `max_pages=1`) |
| `design` | Visual design system (`design-system.json`) and component inventory |
| `functional` | Safe interactive functionality mapping (`interactions.json`, `forms.json`) |
| `redesign` | Complete Website Blueprint (`redesign-brief.md`, `requirements.md`, `implementation-plan.md`) |
| `compare` | Compare original and redesigned websites (`compare-diff.json`) |

---

## Installation

WebAtlas requires **Python 3.10+**.

### Windows PowerShell

```powershell
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m playwright install chromium
```

### macOS / Linux

```bash
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m playwright install chromium
```

---

## Coding Agent Integration

WebAtlas is a **coding-agent skill with supporting executable Python tools** (not a standalone graphical dashboard). Agents read [`SKILL.md`](SKILL.md) and [`references/`](references/) to invoke the CLI scripts and consume the generated `webatlas-output/` blueprint.

### OpenAI Codex

Link or copy the **entire** `WebAtlas/` directory (never copy only `SKILL.md`, because WebAtlas depends on `src/`, `scripts/`, `references/`, and `schemas/`) into your Codex skills directory:

#### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.codex\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.codex\skills\webatlas" -Target "C:\path\to\WebAtlas"
```

#### macOS / Linux

```bash
mkdir -p ~/.codex/skills
ln -s /path/to/WebAtlas ~/.codex/skills/webatlas
```

Codex discovers [`SKILL.md`](SKILL.md) automatically via its YAML frontmatter (`name: webatlas`).

### Claude Code

Link or copy the **entire** `WebAtlas/` directory into your user or project skills directory:

```powershell
# Windows PowerShell (user-wide)
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\webatlas" -Target "C:\path\to\WebAtlas"
```

```bash
# macOS / Linux (user-wide or project-scoped)
ln -s /path/to/WebAtlas ~/.claude/skills/webatlas
ln -s /path/to/WebAtlas .claude/skills/webatlas
```

### Invoke WebAtlas

WebAtlas uses native agent skill discovery (`name: webatlas` in `SKILL.md`).

> **Host syntax note:** Whether literal `/WebAtlas` slash syntax or `$webatlas` mention syntax is recognized as a built-in command depends on the agent host (for example, Claude Code supports `/webatlas` skill invocation, whereas Codex uses `$webatlas` or natural-language skill matching). Natural-language invocations work across both hosts.

#### Native Skill & URL-Based Invocation

```text
$webatlas https://example.com
```

```text
Use WebAtlas on https://example.com
```

```text
Inspect https://example.com before redesigning it.
```

#### Invocation Without a URL

If you invoke WebAtlas without a target URL (e.g., `$webatlas` or `/webatlas`), the skill prompts once:

> `"Which website URL should WebAtlas inspect?"`

Once you reply with the URL, WebAtlas runs in `redesign` mode by default.

#### Execution-Mode Examples

```text
# Full redesign analysis (default mode)
Use WebAtlas on https://example.com

# Quick route discovery
Use WebAtlas on https://example.com mode=quick

# Single-page analysis
Use WebAtlas on https://example.com/about mode=page

# Design audit
Use WebAtlas on https://example.com mode=design

# Functional analysis
Use WebAtlas on https://example.com mode=functional

# Compare original with redesigned website
Use WebAtlas on https://example.com mode=compare compare-target=http://localhost:3000
```

---

## Configuration and CLI

Supported options on `webatlas` / `scripts/crawl_website.py`:

| Option | Default | Description |
|---|---|---|
| `--mode` | `redesign` | `quick`, `deep`, `page`, `design`, `functional`, `redesign`, or `compare` |
| `--max-depth` | `3` | Maximum BFS crawl depth |
| `--max-pages` | `30` | Maximum pages to crawl |
| `--output-dir` | `webatlas-output` | Output directory path |
| `--allowed-domain` | `[]` | Additional allowed domain (repeatable) |
| `--exclude-pattern` | `[]` | Regex URL exclusion filter (repeatable) |
| `--allow-pattern` | `[]` | Regex URL allowlist filter (repeatable) |
| `--no-browser` | `false` | Disable Playwright browser and use static HTTP/HTML fallback |
| `--no-screenshots` | `false` | Skip desktop, tablet, and mobile PNG capture |
| `--ignore-robots` | `false` | Disable `robots.txt` filtering (use only with authorization) |
| `--compare-target` | `None` | Second URL for `compare` mode |
| `--rate-limit` | `0.25` | Delay in seconds between HTTP requests |
| `--timeout` | `15.0` | Request and browser navigation timeout in seconds |

### Common Commands

```bash
# 1. Full redesign blueprint
python scripts/crawl_website.py https://example.com --mode redesign --output-dir webatlas-output

# 2. Quick route discovery
python scripts/crawl_website.py https://example.com --mode quick --max-pages 50 --max-depth 3

# 3. Single-page deep inspection
python scripts/crawl_website.py https://example.com/pricing --mode page --output-dir pricing-audit

# 4. Design system & component audit
python scripts/crawl_website.py https://example.com --mode design --output-dir design-audit

# 5. Functional interaction mapping
python scripts/crawl_website.py https://example.com --mode functional --output-dir functional-audit

# 6. Original vs redesigned comparison
python scripts/crawl_website.py https://example.com --mode compare --compare-target http://localhost:3000 --output-dir compare-audit

# 7. JSON Schema validation
python scripts/validate_output.py webatlas-output
```

---

## Output Structure

```text
webatlas-output/
├── overview.md
├── website-blueprint.json
├── discovery/
│   ├── routes.json
│   ├── sitemap.md
│   ├── navigation-map.json
│   └── external-links.json
├── pages/
│   └── <page-slug>.json
├── components/
│   ├── component-inventory.json
│   └── design-system.json
├── functionality/
│   ├── interactions.json
│   ├── forms.json
│   └── user-flows.json
├── visual-audit/
│   ├── desktop/
│   ├── tablet/
│   ├── mobile/
│   └── findings.md
└── redesign/
    ├── redesign-brief.md
    ├── requirements.md
    └── implementation-plan.md
```

---

## Safety and Limitations

- **Authentication, CAPTCHA & paywalls:** WebAtlas never bypasses authentication controls, CAPTCHAs, paywalls, or anti-bot protections.
- **Safe form inspection:** Forms and validation attributes are inspected without submitting data or triggering consequential actions.
- **Sensitive header redaction:** Headers such as `Authorization`, `Cookie`, and `X-API-Key` are redacted via `sanitize_headers` and never persisted to reports.
- **`robots.txt` awareness:** Respected by default (`--ignore-robots` is opt-in only).
- **Evidence & confidence:** Extracted findings record discovery method, verification status, and confidence (`high`, `medium`, `low`). Inferred route patterns are always marked `inferred`.
- **Static-only fallback:** When Playwright is unavailable or `--no-browser` is set, JS-rendered DOM, computed styles, and interactive state transitions cannot be verified (`estimated_from_css` / `unverified_static_only`).
- **Component reuse limits:** Multi-page component matches are labeled `visually_similar_unverified` because DOM inspection alone cannot verify shared source-code components.

---

## Testing and Quality

Run the test suite and schema validator locally:

```bash
pytest -v
python scripts/validate_output.py examples/sample-output
```

- Automated tests in [`tests/`](tests/) cover URL normalization, route discovery, crawl safety, section extraction, Playwright browser rendering, responsive screenshot generation, and Draft 2020-12 JSON Schema validation (**13 tests passing**).
- Continuous integration runs on Python `3.10`, `3.11`, and `3.12` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Roadmap (Planned)

- Additional framework-specific routing hints (planned)
- Deeper dynamic route and client-side state discovery (planned)
- Expanded interactive widget coverage such as modals, carousels, and filters (planned)
- Visual diffing enhancements for `compare` mode (planned)

---

## Author

Created and maintained by **[Gorav Gumber](https://github.com/goravgumber)**.

---

## License

Licensed under the [MIT License](LICENSE).
