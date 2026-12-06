# Responsive Analysis Reference

Default inspected viewports:
- `desktop`: `1440x900`
- `tablet`: `768x1024`
- `mobile`: `390x844`

For each viewport, WebAtlas records:
- Full-page PNG screenshot under `visual-audit/<viewport>/`
- `horizontal_overflow` (`documentElement.scrollWidth > window.innerWidth + 1`)
- `hidden_sections_count`
- `mobile_nav_detected`
- Explicit `status` (`passed`, `failed`, or `skipped`) and `error` message if an inspection fails.
