# WebAtlas — Website Intelligence & Redesign Discovery Skill

WebAtlas is a portable, reusable reconnaissance skill for coding agents (such as OpenAI Codex and Claude Code). Given a website URL, it discovers routes, extracts ordered page sections, reconstructs navigation and component inventories, safely probes interactive functionality, captures multi-viewport screenshots, extracts design-system measurements, and produces an implementation-ready **Website Blueprint**.

## Why WebAtlas Exists

Redesigning an existing website without structured reconnaissance leads to missed routes, dropped interactive states, broken SEO hierarchy, and inconsistent design tokens. WebAtlas gives coding agents verified structural, visual, and functional evidence before any redesign code is written.

## Requirements

- Python 3.10+
- `httpx`, `beautifulsoup4`, `pydantic`, `jsonschema`
- `playwright` + Chromium (optional but recommended for JS-rendered sites, computed design tokens, interactive probing, and screenshots; falls back gracefully to static HTTP/HTML analysis when unavailable)

## Installation & Browser Setup

```bash
cd WebAtlas
pip install -e ".[dev]"
python -m playwright install chromium
```

## Coding Agent Integration

### OpenAI Codex
Copy or symlink `WebAtlas/` into your Codex skills directory (for example, `~/.codex/skills/webatlas/`). Codex discovers `SKILL.md` automatically via its YAML frontmatter (`name: webatlas`).

### Claude Code
Copy or symlink `WebAtlas/` into `~/.claude/skills/webatlas/` (user-wide) or `.claude/skills/webatlas/` (project-scoped). Claude Code loads `SKILL.md` as the skill entry point and references `references/` and `scripts/` on demand.

**Compatibility Note:** Both agents must be able to execute Python 3.10+ in the workspace/environment. In sandboxed environments without network access or Chromium, WebAtlas automatically falls back to static HTML inspection for local files or reachable URLs and records that limitation in `overview.md`.

## Execution Modes

| Mode | Purpose |
|---|---|
| `quick` | Route discovery, navigation map, and page-type classification |
| `deep` | Comprehensive page, section, SEO, and responsive viewport analysis |
| `page` | Deep inspection of a single page (`max_depth=0`, `max_pages=1`) |
| `design` | Visual design system (`design-system.json`) and component inventory |
| `functional` | Safe interactive functionality mapping (`interactions.json`, `forms.json`) |
| `redesign` | Complete Website Blueprint (`redesign-brief.md`, `requirements.md`, `implementation-plan.md`) |
| `compare` | Compare original and redesigned websites (`compare-diff.json`) |

## Usage Examples

### Full Redesign Blueprint
```bash
python scripts/crawl_website.py https://northstar-studio.example --mode redesign --output-dir webatlas-output
python scripts/validate_output.py webatlas-output
```

### Quick Route & Navigation Audit
```bash
python scripts/crawl_website.py https://northstar-studio.example --mode quick --max-pages 50 --max-depth 3
```

### Single-Page Deep Inspection
```bash
python scripts/crawl_website.py https://northstar-studio.example/pricing --mode page --output-dir pricing-audit
```

### Compare Original vs Redesigned Build
```bash
python scripts/crawl_website.py https://northstar-studio.example --mode compare --compare-target http://localhost:3000 --output-dir compare-audit
```

## Configuration Options

- `--max-depth`: Maximum BFS crawl depth (default `3`)
- `--max-pages`: Maximum pages to crawl (default `30`)
- `--allowed-domain`: Additional allowed domain (repeatable)
- `--exclude-pattern` / `--allow-pattern`: Regex URL filters (repeatable)
- `--output-dir`: Output directory (default `webatlas-output`)
- `--no-browser`: Force static HTTP/HTML mode without Playwright
- `--no-screenshots`: Skip desktop/tablet/mobile PNG capture
- `--ignore-robots`: Disable `robots.txt` filtering (use only with authorization)
- `--rate-limit`: Delay in seconds between HTTP requests (default `0.25`)
- `--timeout`: Request/navigation timeout in seconds (default `15.0`)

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

## Limitations & Safety

- WebAtlas never bypasses authentication, CAPTCHA, paywalls, or anti-bot protections.
- Forms are inspected for structure and validation attributes but are **never submitted**.
- Sensitive headers (`Authorization`, `Cookie`, etc.) are redacted and never persisted to reports.
- Inferred route patterns (e.g., `/blog/{slug}`) are always marked `inferred`, never `confirmed`.
- Component reuse across pages is marked `visually_similar_unverified` unless structural landmark identity is clear, because DOM inspection alone cannot prove shared source-code components.

## Troubleshooting

- **Playwright executable missing**: Run `python -m playwright install chromium`, or pass `--no-browser` for static HTML fallback.
- **Schema validation fails**: Run `python scripts/validate_output.py <output-dir>` to see exact field paths.

## Testing

```bash
pytest
```

See `examples/sample-output/` for a validated sample Website Blueprint generated from a fictional business website (`Northstar Studio`).
