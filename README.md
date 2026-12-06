<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/webatlas-mark-light.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/brand/webatlas-mark.svg">
  <img src="assets/brand/webatlas-mark.svg" alt="WebAtlas logo" width="72" height="72">
</picture>

# Understand any website before you redesign it.

WebAtlas is an open-source website intelligence skill for coding agents. Give it a URL, and it discovers the website's routes, pages, sections, navigation, components, and observable interactions. It then generates a structured Website Blueprint to help developers redesign existing applications without missing important functionality.

<p>
  <a href="https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml"><img src="https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml/badge.svg" alt="WebAtlas CI"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-18181B?labelColor=0D9488" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-18181B?labelColor=0D9488" alt="MIT License"></a>
</p>

**Open-source** &middot; **Python 3.10+** &middot; **Playwright-powered** &middot; **Coding-agent skill + CLI** (not a web app or dashboard)

[Installation](#installation) &middot; [Run Your First Analysis](#run-your-first-analysis) &middot; [Coding Agent Integration](#coding-agent-integration) &middot; [Execution Modes](#execution-modes)

</div>

---

## What Can WebAtlas Do?

### Route Discovery

Find accessible website pages from `robots.txt`, `sitemap.xml`, HTML links, and browser-rendered DOM, and organize them into a route hierarchy.

### Page Section Extraction

Identify individual sections inside every inspected page—such as Hero, About, Features, Services, Pricing, Testimonials, Team, FAQ, Contact, and Footer—while preserving their observed order.

### Navigation Mapping

Understand header navigation, dropdown menus, footer links, breadcrumbs, and internal page relationships.

### Component Discovery

Identify recurring UI patterns across pages such as cards, buttons, headers, footers, and forms.

### Functionality Analysis

Inspect supported observable interactions—such as tabs, accordions, toggles, and form structures—without submitting real forms.

### Design System Extraction

Inspect colors, typography, spacing, border radii, shadows, and layout patterns from rendered pages.

### Responsive Analysis

Capture desktop (`1440×900`), tablet (`768×1024`), and mobile (`390×844`) screenshots and report detectable layout issues such as horizontal overflow.

### Redesign Blueprint

Generate Markdown reports and schema-validated JSON artifacts that another coding agent can use during redesign implementation.

---

## Concrete Example

*Illustrative example for `example.com` (actual discovered routes and sections depend on the target website):*

**Discovered route structure:**

```text
Home
├── About
├── Services
│   ├── Web Development
│   └── Consulting
├── Pricing
├── Blog
└── Contact
```

**Example About page section order:**

1. Header
2. Hero
3. Company Introduction
4. Mission and Vision
5. Team
6. Testimonials
7. Footer

---

## Installation

WebAtlas requires **Python 3.10+**.

### Windows PowerShell

Step 1 — Clone the repository:

```powershell
git clone https://github.com/goravgumber/WebAtlas.git
```

Step 2 — Enter the directory:

```powershell
cd WebAtlas
```

Step 3 — Create a virtual environment:

```powershell
python -m venv .venv
```

Step 4 — Activate the virtual environment:

```powershell
.venv\Scripts\Activate.ps1
```

> If PowerShell blocks script execution, run this process-scoped command first (it only affects your current terminal session):
>
> ```powershell
> Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
> ```

Step 5 — Install dependencies (or `pip install -e ".[dev]"` if you also want `pytest` for running tests):

```powershell
pip install -e .
```

Step 6 — Install the Playwright Chromium browser:

```powershell
python -m playwright install chromium
```

Step 7 — Verify the installation:

```powershell
webatlas --help
```

### macOS / Linux

```bash
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m playwright install chromium
webatlas --help
```

*(Use `pip install -e ".[dev]"` instead of `pip install -e .` if you plan to run the test suite.)*

---

## Run Your First Analysis

With your virtual environment activated, run WebAtlas against a website:

```bash
webatlas https://example.com --mode redesign --output-dir webatlas-output
```

Then validate the generated JSON output:

```bash
python scripts/validate_output.py webatlas-output
```

**What happens during this run:**

1. WebAtlas discovers accessible routes.
2. Inspects reachable pages within the configured crawl limits.
3. Extracts ordered page sections.
4. Maps navigation and recurring UI patterns.
5. Analyzes supported observable interactions safely.
6. Captures desktop, tablet, and mobile screenshots.
7. Extracts design-system information.
8. Generates the Website Blueprint and Markdown reports.

*(Note: Not every route or client-side interaction on every website can always be discovered—for example, pages behind authentication or anti-bot gates are skipped and reported as limitations.)*

---

## Explaining the Output

WebAtlas writes a self-contained output directory:

```text
webatlas-output/
├── overview.md
├── website-blueprint.json
├── discovery/
│   ├── routes.json
│   └── navigation-map.json
├── pages/
│   ├── home.json
│   ├── about.json
│   └── ...
├── components/
│   ├── component-inventory.json
│   └── design-system.json
├── functionality/
│   ├── interactions.json
│   └── forms.json
├── visual-audit/
│   ├── desktop/
│   ├── tablet/
│   └── mobile/
└── redesign/
    ├── redesign-brief.md
    ├── requirements.md
    └── implementation-plan.md
```

| File | Purpose |
|---|---|
| `overview.md` | Crawl summary, coverage counts, and any failures or limitations |
| `website-blueprint.json` | Complete schema-validated JSON blueprint of the site |
| `discovery/routes.json` | All discovered, redirected, broken, orphan, and inferred routes |
| `pages/*.json` | Per-page ordered sections, SEO metadata, and evidence |
| `components/design-system.json` | Measured colors, typography, radii, shadows, and layout patterns |
| `functionality/interactions.json` | Observed interactive controls and safely inspected forms |
| `redesign/redesign-brief.md` | Evidence-backed findings and redesign recommendations |

---

## Coding Agent Integration

WebAtlas can be used in two ways:

- **A. Direct CLI execution:** Run `webatlas` or `python scripts/crawl_website.py` directly in your terminal.
- **B. Coding-agent skill discovery:** Install the **complete `WebAtlas/` repository directory** (never copy only `SKILL.md`, because WebAtlas depends on `src/`, `scripts/`, `references/`, and `schemas/`) into your agent's skill directory.

### OpenAI Codex

- **Skill directory:** `~/.codex/skills/webatlas`
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.codex\skills" | Out-Null
  New-Item -ItemType Junction -Path "$env:USERPROFILE\.codex\skills\webatlas" -Target "C:\path\to\WebAtlas"
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.codex/skills
  ln -s /path/to/WebAtlas ~/.codex/skills/webatlas
  ```
- **Verify & invoke:** Start a new Codex session so `SKILL.md` (`name: webatlas`) is discovered. Invoke using native skill syntax or natural language:
  ```text
  $webatlas https://example.com
  ```

### Claude Code

- **Skill directory:** `~/.claude/skills/webatlas` (user-wide) or `.claude/skills/webatlas` (project-scoped)
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills" | Out-Null
  New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\webatlas" -Target "C:\path\to\WebAtlas"
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.claude/skills
  ln -s /path/to/WebAtlas ~/.claude/skills/webatlas
  ```
- **Verify & invoke:** Start a new Claude Code session. Claude Code supports native slash-style skill invocation or natural language:
  ```text
  /webatlas https://example.com
  ```

### Google Antigravity

- **Skill directory:** `~/.gemini/config/skills/webatlas` (global) or `.agents/skills/webatlas` (workspace-scoped)
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.gemini\config\skills" | Out-Null
  New-Item -ItemType Junction -Path "$env:USERPROFILE\.gemini\config\skills\webatlas" -Target "C:\path\to\WebAtlas"
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.gemini/config/skills
  ln -s /path/to/WebAtlas ~/.gemini/config/skills/webatlas
  ```
- **Verify & invoke:** Start a new conversation or restart Antigravity to refresh skill discovery. Invoke using natural language:
  ```text
  Use WebAtlas on https://example.com in redesign mode.
  ```

> If you invoke WebAtlas without a URL, [`SKILL.md`](SKILL.md) instructs the agent to ask `"Which website URL should WebAtlas inspect?"` and then run in `redesign` mode by default.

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

## Advanced Configuration

<details>
<summary>Advanced CLI options</summary>

Supported options on `webatlas` (and `python scripts/crawl_website.py`):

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

**Examples:**

```bash
# Quick route discovery with custom crawl bounds
webatlas https://example.com --mode quick --max-pages 50 --max-depth 3

# Single-page inspection
webatlas https://example.com/about --mode page --output-dir about-audit

# Design audit only
webatlas https://example.com --mode design --output-dir design-audit

# Functional interaction analysis
webatlas https://example.com --mode functional --output-dir functional-audit

# Compare original vs redesigned build
webatlas https://example.com --mode compare --compare-target http://localhost:3000 --output-dir compare-audit
```

</details>

---

## Safety and Limitations

- **Access boundaries:** WebAtlas never bypasses login walls, CAPTCHAs, paywalls, or anti-bot protections.
- **No real form submissions:** Forms and validation attributes are inspected safely without submitting data.
- **`robots.txt` awareness:** Respected by default (`--ignore-robots` is opt-in only).
- **Confirmed vs. inferred routes:** Pattern-inferred routes (such as `/blog/{slug}`) are always marked `inferred`, never `confirmed`.
- **Static fallback limits:** When Playwright is unavailable or `--no-browser` is used, JavaScript-rendered DOM, computed styles, and interactive state transitions cannot be verified.
- **Component reuse limits:** Multi-page component matches are labeled `visually_similar_unverified` because DOM analysis cannot prove shared source-code components.

---

## Testing and Project Information

Run the test suite and validate the included sample output:

```bash
pytest -v
python scripts/validate_output.py examples/sample-output
```

- **Test suite:** **13 tests passing** in [`tests/`](tests/) (covering URL normalization, route discovery, crawl safety, section extraction, Playwright browser rendering, screenshots, and JSON Schema validation).
- **CI workflow:** Automated tests run on Python `3.10`, `3.11`, and `3.12` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
- **Requirements:** Python `3.10+`.
- **License:** [MIT License](LICENSE).

---

## Author

Created and maintained by **[Gorav Gumber](https://github.com/goravgumber)**.
