# Design System Extraction Reference

WebAtlas distinguishes measured computed styles from static estimates:
- `measurement_method: "computed_style"`: Collected via `window.getComputedStyle` in headless Chromium across `body`, `h1`-`h3`, buttons, and layout containers.
- `measurement_method: "estimated_from_css"`: Fallback parsed from inline `<style>` tags when browser automation is unavailable.

Never treat estimated values as exact design tokens without verifying in the browser.
