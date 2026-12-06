"""URL normalization, classification, and route pattern inference utilities."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "ref",
}

NON_HTML_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".mp4",
    ".mp3",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".css",
    ".js",
    ".json",
    ".xml",
}


def normalize_url(
    raw_url: str,
    base_url: str | None = None,
    *,
    strip_tracking: bool = True,
    keep_query: bool = True,
) -> str:
    """Normalize a URL for deduplication and consistent comparison."""
    joined = urljoin(base_url, raw_url) if base_url else raw_url
    parsed = urlparse(joined.strip())

    scheme = (parsed.scheme or "http").lower()
    netloc = parsed.netloc.lower()

    # Remove default ports
    if netloc.endswith(":80") and scheme == "http":
        netloc = netloc[:-3]
    elif netloc.endswith(":443") and scheme == "https":
        netloc = netloc[:-4]

    path = parsed.path or "/"
    # Collapse duplicate slashes
    path = re.sub(r"/{2,}", "/", path)
    # Normalize root index.html to /
    if path.lower() == "/index.html":
        path = "/"
    # Remove trailing slash except for root
    if path != "/" and path.endswith("/"):
        path = path[:-1]

    query = ""
    if keep_query and parsed.query:
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        if strip_tracking:
            pairs = [(k, v) for k, v in pairs if k.lower() not in TRACKING_PARAMS]
        pairs.sort(key=lambda item: (item[0], item[1]))
        query = urlencode(pairs)

    return urlunparse((scheme, netloc, path, "", query, ""))


def strip_query(url: str) -> str:
    """Return URL without query string or fragment."""
    parsed = urlparse(url)
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def extract_fragment(raw_url: str) -> str | None:
    """Return fragment if URL is an in-page anchor or contains a fragment."""
    parsed = urlparse(raw_url.strip())
    return parsed.fragment or None


def is_ignorable_href(href: str) -> bool:
    """Return True for javascript:, mailto:, tel:, data:, or empty hrefs."""
    h = href.strip().lower()
    return (
        not h
        or h.startswith("javascript:")
        or h.startswith("mailto:")
        or h.startswith("tel:")
        or h.startswith("data:")
        or h.startswith("blob:")
    )


def is_asset_url(url: str) -> bool:
    """Check if URL points to a static non-HTML asset by file extension."""
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in NON_HTML_EXTENSIONS)


def is_internal_url(url: str, root_url: str, allowed_domains: list[str] | None = None) -> bool:
    """Check whether URL belongs to the target domain or explicitly allowed domains."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https", ""):
        return False
    host = parsed.netloc.lower().split(":")[0]
    root_host = urlparse(root_url).netloc.lower().split(":")[0]
    if not host:
        return True
    allowed = {root_host}
    if allowed_domains:
        allowed.update(d.lower().split(":")[0] for d in allowed_domains if d)
    return host in allowed


def matches_url_filters(
    url: str,
    allowed_patterns: list[str] | None = None,
    excluded_patterns: list[str] | None = None,
) -> bool:
    """Return True if URL passes allowed and excluded regex patterns."""
    if excluded_patterns:
        for pat in excluded_patterns:
            if re.search(pat, url):
                return False
    if allowed_patterns:
        return any(re.search(pat, url) for pat in allowed_patterns)
    return True


def url_to_slug(url: str) -> str:
    """Convert a URL path to a safe, deterministic filename/identifier slug."""
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        base = "home"
    else:
        base = re.sub(r"[^a-zA-Z0-9_-]+", "-", path).strip("-").lower() or "page"
    if parsed.query:
        q_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", parsed.query).strip("-").lower()
        if q_slug:
            base = f"{base}--{q_slug[:32]}"
    return base[:80]


def infer_route_patterns(paths: list[str]) -> list[dict[str, Any]]:
    """Infer dynamic route patterns from sibling paths (e.g., /blog/a, /blog/b -> /blog/{slug})."""
    grouped: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for p in paths:
        parts = [seg for seg in p.strip("/").split("/") if seg]
        if len(parts) >= 2:
            prefix = tuple(parts[:-1])
            grouped[prefix].append(p)

    patterns: list[dict[str, Any]] = []
    for prefix, members in grouped.items():
        unique_members = sorted(set(members))
        if len(unique_members) >= 2:
            last_segments = [m.strip("/").split("/")[-1] for m in unique_members]
            is_numeric = all(seg.isdigit() for seg in last_segments)
            placeholder = "{id}" if is_numeric else "{slug}"
            pattern = "/" + "/".join([*prefix, placeholder])
            patterns.append(
                {
                    "pattern": pattern,
                    "examples": unique_members[:10],
                    "count": len(unique_members),
                }
            )
    return patterns
