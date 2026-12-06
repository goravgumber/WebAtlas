# Interaction Analysis Reference

WebAtlas inspects interactive controls without causing side effects.

## Safe Probing Behavior
- **Tabs (`[role="tab"]`, `[data-tab]`)**: Clicks and records `aria-selected` / target panel state changes.
- **Accordions (`details > summary`, `button[aria-expanded]`)**: Clicks and records `aria-expanded` state transitions.
- **Forms**: Inspects input names, types, `required` attributes, and `action` URLs **without submitting**. Marked `safety_skipped: true`.
- **Destructive / Consequential Controls**: Buttons matching `delete`, `purchase`, `checkout`, `submit`, `register`, `logout`, etc. are never clicked.

## Static Fallback
When Playwright Chromium is unavailable, controls are inventoried from static HTML with `verified: false` and `verification_status: "unverified_static_only"`.
