# Route Discovery Reference

WebAtlas discovers routes via:
1. `robots.txt` (`Sitemap:` directives and `Disallow:` awareness)
2. `sitemap.xml` and sitemap index files (recursive XML parsing)
3. Static HTML `<a href>`, `<header>`, `<nav>`, `<footer>`, `<link rel="canonical">`, and pagination links
4. Headless Chromium rendered DOM links (when Playwright is available)
5. Sibling URL pattern inference (e.g., `/blog/post-1`, `/blog/post-2` -> `/blog/{slug}`)

## Route Classifications

- `confirmed`: Directly fetched with HTTP 2xx/3xx and verified
- `inferred`: Pattern inferred from sibling routes; never reported as `confirmed`
- `redirected`: Target redirected to another normalized internal URL
- `duplicate`: Canonical URL points to a different normalized URL
- `broken`: HTTP 4xx/5xx (excluding 401/403)
- `inaccessible`: HTTP 401/403, blocked by `robots.txt`, or network failure
- `orphan`: Present in `sitemap.xml` with zero inbound internal links
- `query_variation`: Same normalized path as an existing route with different non-tracking query parameters
- `anchor`: In-page `#fragment` link
