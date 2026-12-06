"""Route Discovery Engine for WebAtlas."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from webatlas.browser import BrowserSession
from webatlas.models import CrawlConfig, DiscoveryStatus, RouteRecord
from webatlas.safety import USER_AGENT, RateLimiter, RobotsPolicy, fetch_robots_policy
from webatlas.seo_nav import classify_page_type, infer_route_template
from webatlas.url_utils import (
    extract_fragment,
    infer_route_patterns,
    is_asset_url,
    is_ignorable_href,
    is_internal_url,
    matches_url_filters,
    normalize_url,
    strip_query,
    url_to_slug,
)


@dataclass
class FetchedPage:
    url: str
    final_url: str
    status_code: int | None
    html: str
    rendered_with_browser: bool = False
    canonical_url: str | None = None
    error: str | None = None


@dataclass
class DiscoveryResult:
    routes: list[RouteRecord] = field(default_factory=list)
    pages_cache: dict[str, FetchedPage] = field(default_factory=dict)
    external_links: list[dict[str, str]] = field(default_factory=list)
    inbound_links: dict[str, set[str]] = field(default_factory=dict)
    outbound_links: dict[str, set[str]] = field(default_factory=dict)
    robots_policy: RobotsPolicy = field(default_factory=RobotsPolicy)
    limitations: list[str] = field(default_factory=list)
    skipped_queued_urls: int = 0


def _parse_sitemap_xml(
    sitemap_url: str,
    client: httpx.Client,
    rate_limiter: RateLimiter,
    seen_sitemaps: set[str],
    depth: int = 0,
) -> list[str]:
    """Recursively parse sitemap.xml or sitemap index files."""
    if depth > 3 or sitemap_url in seen_sitemaps:
        return []
    seen_sitemaps.add(sitemap_url)
    urls: list[str] = []
    try:
        rate_limiter.wait()
        resp = client.get(sitemap_url, follow_redirects=True)
        if resp.status_code >= 400 or not resp.text.strip():
            return []
        root = ET.fromstring(resp.text)
        tag = root.tag.lower()
        if tag.endswith("sitemapindex"):
            for loc in root.iter():
                if loc.tag.lower().endswith("loc") and loc.text:
                    urls.extend(
                        _parse_sitemap_xml(
                            loc.text.strip(),
                            client,
                            rate_limiter,
                            seen_sitemaps,
                            depth + 1,
                        )
                    )
        elif tag.endswith("urlset"):
            for loc in root.iter():
                if loc.tag.lower().endswith("loc") and loc.text:
                    urls.append(loc.text.strip())
    except Exception:
        return []
    return urls


def _extract_links_with_context(
    html: str, base_url: str
) -> tuple[list[tuple[str, str]], str | None, str | None]:
    """Extract (href, discovery_method) pairs, canonical URL, and title from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    title_el = soup.find("title")
    title = title_el.get_text(strip=True) if title_el else None

    canonical_el = soup.find("link", rel=lambda r: r and "canonical" in r)
    canonical_url = (
        urljoin(base_url, canonical_el["href"].strip())
        if canonical_el and canonical_el.get("href")
        else None
    )

    links: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if is_ignorable_href(href):
            continue
        method = "internal_anchor_link"
        if a.find_parent("header") or a.find_parent("nav"):
            method = "navigation_link"
        elif a.find_parent("footer"):
            method = "footer_link"
        elif a.get("rel") and "next" in a.get("rel", []):
            method = "pagination_link"
        links.append((href, method))

    for link_next in soup.find_all("link", rel=lambda r: r and "next" in r):
        if link_next.get("href"):
            links.append((link_next["href"].strip(), "pagination_link"))

    return links, canonical_url, title


def _fetch_http(
    url: str,
    client: httpx.Client,
    rate_limiter: RateLimiter,
    max_retries: int,
) -> FetchedPage:
    """Fetch a URL over HTTPX with retries and timeout handling."""
    last_error: str | None = None
    for attempt in range(max_retries + 1):
        try:
            rate_limiter.wait()
            resp = client.get(url, follow_redirects=True)
            content_type = resp.headers.get("content-type", "").lower()
            html = resp.text if ("html" in content_type or not content_type) else ""
            return FetchedPage(
                url=url,
                final_url=str(resp.url),
                status_code=resp.status_code,
                html=html,
                rendered_with_browser=False,
            )
        except Exception as exc:
            last_error = str(exc)
            if attempt >= max_retries:
                break
    return FetchedPage(
        url=url,
        final_url=url,
        status_code=None,
        html="",
        rendered_with_browser=False,
        error=last_error or "Unknown request error",
    )


def discover_routes(
    config: CrawlConfig,
    browser: BrowserSession | None = None,
) -> DiscoveryResult:
    """Run route discovery and bounded BFS crawl for the target website."""
    result = DiscoveryResult()
    root_norm = normalize_url(config.target_url)
    rate_limiter = RateLimiter(config.rate_limit_seconds)

    headers = {"User-Agent": USER_AGENT, **config.auth_headers}
    with httpx.Client(timeout=config.request_timeout, headers=headers) as client:
        # 1. robots.txt
        robots = fetch_robots_policy(
            root_norm, client, respect_robots=config.respect_robots_txt
        )
        result.robots_policy = robots
        if robots.error:
            result.limitations.append(f"robots.txt notice: {robots.error}")

        # 2. Sitemaps
        sitemap_candidates = list(robots.sitemaps)
        parsed_root = urlparse(root_norm)
        default_sitemap = f"{parsed_root.scheme}://{parsed_root.netloc}/sitemap.xml"
        if default_sitemap not in sitemap_candidates:
            sitemap_candidates.append(default_sitemap)

        sitemap_urls: set[str] = set()
        seen_sitemaps: set[str] = set()
        for sm_url in sitemap_candidates:
            for found in _parse_sitemap_xml(sm_url, client, rate_limiter, seen_sitemaps):
                norm = normalize_url(found, root_norm)
                if (
                    is_internal_url(norm, root_norm, config.allowed_domains)
                    and matches_url_filters(
                        norm, config.allowed_patterns, config.excluded_patterns
                    )
                    and not is_asset_url(norm)
                ):
                    sitemap_urls.add(norm)

        # 3. BFS queue
        queue: deque[tuple[str, int, str, str | None]] = deque()
        queue.append((root_norm, 0, "seed_url", None))
        for sm_u in sorted(sitemap_urls):
            if sm_u != root_norm:
                queue.append((sm_u, 1, "sitemap_xml", None))

        route_records: dict[str, RouteRecord] = {}
        seen_base_paths: dict[str, str] = {}
        anchor_records: dict[str, RouteRecord] = {}
        crawled_count = 0

        def _ensure_route(
            norm_url: str,
            depth: int,
            method: str,
            source_url: str | None,
            status: DiscoveryStatus = DiscoveryStatus.CONFIRMED,
        ) -> RouteRecord:
            if norm_url not in route_records:
                parsed = urlparse(norm_url)
                path = parsed.path or "/"
                if parsed.query:
                    path = f"{path}?{parsed.query}"
                route_records[norm_url] = RouteRecord(
                    id=f"route-{url_to_slug(norm_url)}",
                    url=norm_url,
                    normalized_path=path,
                    discovery_status=status,
                    discovery_methods=[method],
                    depth=depth,
                    source_urls=[source_url] if source_url else [],
                )
            else:
                rec = route_records[norm_url]
                if method not in rec.discovery_methods:
                    rec.discovery_methods.append(method)
                if source_url and source_url not in rec.source_urls:
                    rec.source_urls.append(source_url)
            return route_records[norm_url]

        visited: set[str] = set()
        while queue and crawled_count < config.max_pages:
            current_url, depth, method, source_url = queue.popleft()
            if current_url in visited:
                _ensure_route(current_url, depth, method, source_url)
                continue
            if depth > config.max_depth:
                continue
            if not matches_url_filters(
                current_url, config.allowed_patterns, config.excluded_patterns
            ):
                continue

            # Check robots.txt
            if not robots.is_allowed(current_url):
                rec = _ensure_route(
                    current_url,
                    depth,
                    method,
                    source_url,
                    status=DiscoveryStatus.INACCESSIBLE,
                )
                rec.notes = "Blocked by robots.txt"
                visited.add(current_url)
                continue

            visited.add(current_url)
            crawled_count += 1

            # Check query variation against already seen base path
            base_only = strip_query(current_url)
            parsed_curr = urlparse(current_url)
            if parsed_curr.query and base_only in seen_base_paths:
                rec = _ensure_route(
                    current_url,
                    depth,
                    method,
                    source_url,
                    status=DiscoveryStatus.QUERY_VARIATION,
                )
                rec.duplicate_of = seen_base_paths[base_only]
            else:
                seen_base_paths.setdefault(base_only, current_url)
                rec = _ensure_route(current_url, depth, method, source_url)

            # Fetch via HTTPX first
            fetched = _fetch_http(
                current_url, client, rate_limiter, config.max_retries
            )

            # Optionally render with Playwright for JS-rendered DOM & links
            rendered_links: list[str] = []
            if (
                browser is not None
                and browser.available
                and (fetched.status_code is None or fetched.status_code < 400)
            ):
                b_res = browser.fetch_rendered(
                    current_url, extra_headers=config.auth_headers
                )
                if not b_res.error and b_res.html:
                    fetched = FetchedPage(
                        url=current_url,
                        final_url=b_res.final_url,
                        status_code=b_res.status or fetched.status_code,
                        html=b_res.html,
                        rendered_with_browser=True,
                        canonical_url=b_res.canonical_url,
                    )
                    rendered_links = b_res.rendered_links

            rec.http_status = fetched.status_code
            norm_final = normalize_url(fetched.final_url)

            if fetched.error and fetched.status_code is None:
                rec.discovery_status = DiscoveryStatus.INACCESSIBLE
                rec.notes = fetched.error
                continue

            if fetched.status_code in (401, 403):
                rec.discovery_status = DiscoveryStatus.INACCESSIBLE
                rec.notes = f"HTTP {fetched.status_code} access restricted"
                continue

            if fetched.status_code is not None and fetched.status_code >= 400:
                rec.discovery_status = DiscoveryStatus.BROKEN
                rec.notes = f"HTTP {fetched.status_code}"
                continue

            if norm_final != current_url and is_internal_url(
                norm_final, root_norm, config.allowed_domains
            ):
                rec.discovery_status = DiscoveryStatus.REDIRECTED
                rec.redirect_target = norm_final
                if norm_final not in visited:
                    queue.append((norm_final, depth, "redirect_target", current_url))

            result.pages_cache[current_url] = fetched
            if norm_final not in result.pages_cache:
                result.pages_cache[norm_final] = fetched

            if not fetched.html:
                continue

            extracted_links, canonical_raw, title = _extract_links_with_context(
                fetched.html, fetched.final_url
            )
            rec.title = title
            if fetched.canonical_url:
                canonical_raw = fetched.canonical_url
            if canonical_raw:
                norm_canon = normalize_url(canonical_raw, fetched.final_url)
                rec.canonical_url = norm_canon
                if (
                    norm_canon != current_url
                    and norm_canon != norm_final
                    and rec.discovery_status == DiscoveryStatus.CONFIRMED
                ):
                    rec.discovery_status = DiscoveryStatus.DUPLICATE
                    rec.duplicate_of = norm_canon

            # Merge browser-rendered links
            seen_hrefs = {h for h, _ in extracted_links}
            for r_href in rendered_links:
                if r_href not in seen_hrefs:
                    extracted_links.append((r_href, "browser_rendered_link"))
                    seen_hrefs.add(r_href)

            for raw_href, link_method in extracted_links:
                frag = extract_fragment(raw_href)
                if raw_href.startswith("#") and frag:
                    anchor_url = f"{current_url}#{frag}"
                    if anchor_url not in anchor_records:
                        anchor_records[anchor_url] = RouteRecord(
                            id=f"anchor-{url_to_slug(current_url)}-{frag[:24]}",
                            url=anchor_url,
                            normalized_path=f"{rec.normalized_path}#{frag}",
                            discovery_status=DiscoveryStatus.ANCHOR,
                            discovery_methods=[link_method],
                            depth=depth,
                            source_urls=[current_url],
                        )
                    continue

                abs_url = urljoin(fetched.final_url, raw_href)
                norm_target = normalize_url(abs_url)

                if not is_internal_url(norm_target, root_norm, config.allowed_domains):
                    result.external_links.append(
                        {"source": current_url, "target": abs_url, "method": link_method}
                    )
                    continue

                if is_asset_url(norm_target):
                    continue

                result.outbound_links.setdefault(current_url, set()).add(norm_target)
                result.inbound_links.setdefault(norm_target, set()).add(current_url)

                if (
                    norm_target not in visited
                    and depth + 1 <= config.max_depth
                    and matches_url_filters(
                        norm_target, config.allowed_patterns, config.excluded_patterns
                    )
                ):
                    queue.append((norm_target, depth + 1, link_method, current_url))
                elif not matches_url_filters(
                    norm_target, config.allowed_patterns, config.excluded_patterns
                ):
                    rec_ex = _ensure_route(
                        norm_target,
                        depth + 1,
                        link_method,
                        current_url,
                        status=DiscoveryStatus.EXCLUDED,
                    )
                    if not rec_ex.notes:
                        rec_ex.notes = "Excluded by URL filter"
                elif norm_target not in visited and depth + 1 > config.max_depth:
                    rec_sk = _ensure_route(
                        norm_target,
                        depth + 1,
                        link_method,
                        current_url,
                        status=DiscoveryStatus.SKIPPED,
                    )
                    if not rec_sk.notes:
                        rec_sk.notes = f"Skipped: exceeds max_depth={config.max_depth} (not audited)"
                else:
                    _ensure_route(norm_target, depth + 1, link_method, current_url)

        # 4. Mark orphan pages (found in sitemap only, zero inbound internal links, not root)
        for u, rec in route_records.items():
            if (
                u != root_norm
                and rec.discovery_status == DiscoveryStatus.CONFIRMED
                and "sitemap_xml" in rec.discovery_methods
                and len(result.inbound_links.get(u, set())) == 0
            ):
                rec.discovery_status = DiscoveryStatus.ORPHAN
                rec.notes = "Found in sitemap.xml with no inbound internal links"

        # 5. Infer dynamic route patterns (never marked confirmed)
        all_paths_for_patterns = [
            r.normalized_path
            for r in route_records.values()
            if r.discovery_status
            in (DiscoveryStatus.CONFIRMED, DiscoveryStatus.ORPHAN, DiscoveryStatus.SKIPPED)
            and "?" not in r.normalized_path
        ]
        inferred = infer_route_patterns(all_paths_for_patterns)
        inferred_pattern_list = [inf["pattern"] for inf in inferred]

        if crawled_count >= config.max_pages and queue:
            skipped_unique: set[str] = set()
            for q_url, q_depth, q_method, q_src in queue:
                if q_url not in visited:
                    skipped_unique.add(q_url)
                    if q_url not in route_records:
                        rec_q = _ensure_route(
                            q_url,
                            q_depth,
                            q_method,
                            q_src,
                            status=DiscoveryStatus.SKIPPED,
                        )
                        rec_q.notes = (
                            f"Queued URL skipped due to max_pages={config.max_pages} (not audited)"
                        )
            result.skipped_queued_urls = len(skipped_unique)
            result.limitations.append(
                f"Crawl stopped at max_pages={config.max_pages}; {len(queue)} queued URLs "
                f"({len(skipped_unique)} unique) were skipped and NOT audited."
            )

        all_routes = list(route_records.values()) + list(anchor_records.values())
        for r in all_routes:
            if not r.page_type:
                r.page_type = classify_page_type(r.url, "", r.title)
            if not r.template:
                r.template = (
                    r.pattern
                    if r.pattern
                    else infer_route_template(r.normalized_path, inferred_pattern_list)
                )

        for inf in inferred:
            pat = inf["pattern"]
            all_routes.append(
                RouteRecord(
                    id=f"inferred-{url_to_slug(pat)}",
                    url=urljoin(root_norm, pat),
                    normalized_path=pat,
                    discovery_status=DiscoveryStatus.INFERRED,
                    discovery_methods=["pattern_inference"],
                    pattern=pat,
                    template=pat,
                    page_type=classify_page_type(urljoin(root_norm, pat), "", None),
                    depth=1,
                    notes=f"Inferred from {inf['count']} sibling routes: {', '.join(inf['examples'][:3])}",
                )
            )

        result.routes = all_routes
        return result
