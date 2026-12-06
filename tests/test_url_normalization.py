"""Tests for URL normalization, internal/external checks, and pattern inference."""

from webatlas.url_utils import (
    infer_route_patterns,
    is_internal_url,
    normalize_url,
    strip_query,
)


def test_normalize_url_strips_tracking_and_trailing_slash():
    u1 = normalize_url("HTTPS://Example.COM:443/about/?utm_source=x&b=2&a=1#team")
    u2 = normalize_url("https://example.com/about?a=1&b=2")
    assert u1 == "https://example.com/about?a=1&b=2"
    assert u1 == u2


def test_normalize_root_index_html():
    assert normalize_url("https://example.com/index.html") == "https://example.com/"


def test_strip_query():
    assert strip_query("https://example.com/blog?page=2") == "https://example.com/blog"


def test_internal_vs_external():
    root = "https://example.com"
    assert is_internal_url("https://example.com/about", root) is True
    assert is_internal_url("https://other.org/docs", root) is False
    assert is_internal_url("https://docs.example.com/guide", root, ["docs.example.com"]) is True


def test_infer_route_patterns():
    patterns = infer_route_patterns(["/blog/post-one", "/blog/post-two", "/users/10", "/users/20"])
    pat_map = {p["pattern"]: p for p in patterns}
    assert "/blog/{slug}" in pat_map
    assert "/users/{id}" in pat_map
