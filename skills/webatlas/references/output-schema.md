# Output Schema & Directory Structure

Every run writes a self-contained output directory:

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

Validate any output directory with:
```bash
python scripts/validate_output.py webatlas-output
```
