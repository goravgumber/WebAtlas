# Section Extraction Reference

Each page is decomposed into ordered `SectionRecord` entries preserving the actual DOM order (`order: 1..N`).

## Recognized Section Types
Common patterns include `header`, `hero`, `about`, `mission`, `features`, `services`, `products`, `statistics`, `pricing`, `testimonials`, `team`, `portfolio`, `faq`, `newsletter`, `contact`, `final_cta`, and `footer`.

Unnamed or unusual sections receive `section_type: "custom"` and a descriptive name derived from their primary heading, `aria-label`, or order (`Section: <Heading>` or `Content Section <N>`).

## Extracted Fields
- `id`, `name`, `section_type`, `order`, `purpose`
- `heading`, `subheading`, `content_summary`, `descriptions`
- `images_and_media`, `ctas`, `ui_components`, `layout_structure`, `background_and_styling`
- `interactive_elements`, `evidence` (source URL, CSS selector, screenshot ref, discovery method, verification status, confidence)
