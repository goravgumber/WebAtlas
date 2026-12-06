<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/webatlas-mark-light.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/brand/webatlas-mark.svg">
  <img src="assets/brand/webatlas-mark.svg" alt="WebAtlas logo" width="72" height="72">
</picture>

# WebAtlas

### Understand any website before you redesign it.

An open-source website intelligence Agent Skill that lets coding agents inspect an existing website and generate an evidence-backed blueprint before redesigning or rebuilding it.

[![WebAtlas CI](https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml/badge.svg)](https://github.com/goravgumber/WebAtlas/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-18181B?labelColor=0D9488)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/license-MIT-18181B?labelColor=0D9488)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-portable%20format-0D9488)](skills/webatlas/SKILL.md)

[Overview](#overview) &middot; [Installation](#installation) &middot; [Usage](#usage) &middot; [Output](#output) &middot; [Agent Integration](#agent-integration) &middot; [Testing](#testing)

</div>

---

## Overview

Redesigning an existing website without structured reconnaissance leads to missed routes, dropped interactive states, broken SEO hierarchy, and inconsistent UI components.

**WebAtlas** is a portable [Agent Skill](skills/webatlas/SKILL.md) powered by Python and Playwright. Give it a URL, and your coding agent (or terminal CLI) inspects the live site and produces a schema-validated **Website Blueprint** you can hand directly to a redesign implementation workflow.

### What WebAtlas can do

- **Discover website routes and pages** from `robots.txt`, `sitemap.xml`, HTML links, and browser-rendered DOM.
- **Extract ordered page sections** (Hero, About, Features, Services, Pricing, Testimonials, Team, FAQ, Contact, Footer, and custom sections).
- **Map header, footer, and navigation** including dropdowns, breadcrumbs, inbound/outbound link graphs, and orphan pages.
- **Identify recurring visual components** across pages such as headers, footers, cards, buttons, and forms.
- **Inspect observable interactions safely** (tabs, accordions, toggles, and form field structures without submitting real forms).
- **Extract colors, typography, spacing, shadows, and design tokens** from computed browser styles (with static CSS fallback).
- **Capture desktop, tablet, and mobile screenshots** (`1440×900`, `768×1024`, `390×844`) and detect horizontal overflow.
- **Generate a complete Website Blueprint** validated against Draft 2020-12 JSON Schemas.
- **Produce a practical redesign brief, requirements, and implementation plan** separating observed facts from unverified assumptions.

---

## Workflow

```text
/webatlas https://example.com
        |
        v
Route discovery
        |
        v
Page and section analysis
        |
        v
Navigation and component mapping
        |
        v
Design and functionality audit
        |
        v
Responsive screenshots
        |
        v
Validated Website Blueprint
        |
        v
Redesign-ready reports
```

---

## Practical Example

*Illustrative example for `https://example.com` (actual discovered routes and sections depend on the target website):*

**Discovered route hierarchy:**

```text
Home (/)
├── About (/about)
├── Services (/services)
│   ├── Web Development (/services/web-development)
│   └── Consulting (/services/consulting)
├── Pricing (/pricing)
├── Blog (/blog)
└── Contact (/contact)
```

**Example `/about` page section order:**

1. Header
2. Hero
3. Company Introduction
4. Mission & Vision
5. Team
6. Testimonials
7. Footer

**Resulting reports:** `overview.md`, `website-blueprint.json`, `discovery/routes.json`, `pages/about.json`, `components/design-system.json`, `functionality/interactions.json`, and `redesign/redesign-brief.md`. See [`examples/sample-output/`](examples/sample-output/) for a validated output bundle generated from the local test fixture.

---

## Installation

WebAtlas requires **Python 3.10+**.

### Windows PowerShell

```powershell
git clone https://github.com/goravgumber/WebAtlas.git
cd WebAtlas
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
python -m playwright install chromium
webatlas --help
```

> If PowerShell blocks `.venv\Scripts\Activate.ps1`, run this process-scoped command first (it only affects the current terminal):
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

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

*(To run the test suite as well, install dev dependencies with `pip install -e ".[dev]"`.)*

---

## Usage

### Through a coding agent

```text
/webatlas https://example.com
```

Or invoke without a URL (`Use WebAtlas`) and the skill will ask once: `"Which website URL should WebAtlas inspect?"`, defaulting to `redesign` mode.

### Direct CLI execution

Run a full redesign analysis and validate the generated output:

```bash
webatlas https://example.com --mode redesign --output-dir webatlas-output
python scripts/validate_output.py webatlas-output
```

### Execution modes

| Mode | Purpose |
|---|---|
| `quick` | Route discovery, navigation map, and page-type classification |
| `deep` | Full route discovery, ordered page sections, SEO, and responsive audit |
| `page` | Deep inspection of a single target URL (`max_depth=0`, `max_pages=1`) |
| `design` | Visual design system (`design-system.json`) and component inventory |
| `functional` | Safe interactive functionality mapping (`interactions.json`, `forms.json`) |
| `redesign` | Complete Website Blueprint (`redesign-brief.md`, `requirements.md`, `implementation-plan.md`) |
| `compare` | Compare original and redesigned websites (`compare-diff.json`) |

<details>
<summary>Advanced CLI options</summary>

```bash
webatlas <url> [options]
```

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

</details>

---

## Output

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
│   ├── home.json
│   └── ...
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

| File | What it contains |
|---|---|
| `overview.md` | Crawl coverage summary, failures, and limitations |
| `website-blueprint.json` | Complete schema-validated blueprint of the inspected site |
| `discovery/routes.json` | Confirmed, redirected, broken, orphan, skipped, excluded, and inferred routes |
| `pages/*.json` | Ordered sections, SEO metadata, and DOM/screenshot evidence per page |
| `components/design-system.json` | Colors, typography, radii, shadows, and layout tokens |
| `functionality/interactions.json` | Observed interactive controls and safely inspected forms |
| `redesign/redesign-brief.md` | Facts, evidence-backed issues, improvements, and assumptions |

---

## Agent Integration

Install the canonical skill package at [`skills/webatlas/`](skills/webatlas/) after installing the Python package (`pip install -e .` in your active environment). Restart your agent or start a new session to refresh skill discovery.

### Google Antigravity

- **Global:** `~/.gemini/config/skills/webatlas` (or workspace-local `.agents/skills/webatlas`)
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force "$HOME\.gemini\config\skills" | Out-Null
  Copy-Item -Path ".\skills\webatlas" -Destination "$HOME\.gemini\config\skills\webatlas" -Recurse -Force
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.gemini/config/skills
  cp -R skills/webatlas ~/.gemini/config/skills/webatlas
  ```
- **Invocation:** Natural-language skill activation (e.g., `Use WebAtlas on https://example.com`). *Note: Antigravity CLI reserves `/...` shortcuts for built-in commands; user skills activate via skill discovery.*

### OpenAI Codex

- **Global:** `~/.agents/skills/webatlas` (or project-local `.agents/skills/webatlas`)
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
  Copy-Item -Path ".\skills\webatlas" -Destination "$HOME\.agents\skills\webatlas" -Recurse -Force
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.agents/skills
  cp -R skills/webatlas ~/.agents/skills/webatlas
  ```
- **Invocation:** `$webatlas https://example.com` or natural language.

### Claude Code

- **Global:** `~/.claude/skills/webatlas` (or project-local `.claude/skills/webatlas`)
- **Windows PowerShell:**
  ```powershell
  New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
  Copy-Item -Path ".\skills\webatlas" -Destination "$HOME\.claude\skills\webatlas" -Recurse -Force
  ```
- **macOS / Linux:**
  ```bash
  mkdir -p ~/.claude/skills
  cp -R skills/webatlas ~/.claude/skills/webatlas
  ```
- **Invocation:** `/webatlas https://example.com` or natural language.

### Compatibility status

| Host | Status | Notes |
|---|---|---|
| Python CLI (`webatlas`) | Tested | Verified on Windows with Python 3.12 and Playwright Chromium |
| Google Antigravity | Documented; interactive chat unverified | Official skill path and `SKILL.md` format verified; live GUI/chat session activation not tested from CLI |
| OpenAI Codex | Documented; runtime unverified | Official `.agents/skills` path documented; `codex` CLI not installed in test environment |
| Claude Code | Documented; runtime unverified | Official `.claude/skills` path documented; authenticated chat session not tested |

---

## Safety and Limitations

- Never bypasses login walls, CAPTCHAs, paywalls, or anti-bot protections.
- Inspects forms safely without submitting real data or triggering destructive actions.
- Respects `robots.txt` by default (`--ignore-robots` is opt-in only) and redacts sensitive headers (`Authorization`, `Cookie`).
- Distinguishes `inferred` route patterns from `confirmed` routes, and marks bounded unvisited URLs as `skipped` (`not_audited`).
- Records overlay/cookie-banner pointer interceptions as `blocked` testing limitations rather than broken controls, and `networkidle` timeout fallbacks as `inconclusive`.
- Automated accessibility checks cover basic structural and sampled computed-style signals only and never establish complete WCAG compliance.
- Marks static-fallback runs (`--no-browser`) as `estimated_from_css` / `unverified_static_only` and multi-page DOM matches as `visually_similar_unverified`.

---

## Testing

```bash
python skills/webatlas/scripts/validate_skill.py
python scripts/validate_output.py examples/sample-output
pytest -v
```

Automated CI runs on Python `3.10`, `3.11`, and `3.12` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Maintainer & License

Created and maintained by **[Gorav Gumber](https://github.com/goravgumber)**.

Released under the [MIT License](LICENSE).
