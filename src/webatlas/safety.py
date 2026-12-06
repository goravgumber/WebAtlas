"""Crawl safety, robots.txt awareness, rate limiting, and sensitive data protection."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Iterable
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "WebAtlas/0.1 (+https://webatlas.dev; reconnaissance-bot)"

SENSITIVE_HEADER_KEYS = {
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-auth-token",
    "proxy-authorization",
}

SENSITIVE_INPUT_TYPES = {"password", "hidden"}


@dataclass
class RobotsPolicy:
    """Parsed robots.txt policy including sitemap directives."""

    parser: RobotFileParser | None = None
    sitemaps: list[str] = field(default_factory=list)
    raw_loaded: bool = False
    error: str | None = None

    def is_allowed(self, url: str, user_agent: str = USER_AGENT) -> bool:
        if not self.raw_loaded or self.parser is None:
            return True
        try:
            return self.parser.can_fetch(user_agent, url)
        except Exception:
            return True


def fetch_robots_policy(
    root_url: str,
    client: httpx.Client,
    respect_robots: bool = True,
) -> RobotsPolicy:
    """Fetch and parse robots.txt for the target site."""
    parsed = urlparse(root_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    policy = RobotsPolicy()
    if not respect_robots:
        return policy
    try:
        resp = client.get(robots_url, follow_redirects=True)
        if resp.status_code >= 400:
            policy.error = f"HTTP {resp.status_code} fetching robots.txt"
            return policy
        lines = resp.text.splitlines()
        rp = RobotFileParser()
        rp.parse(lines)
        sitemaps: list[str] = []
        for line in lines:
            m = re.match(r"^\s*Sitemap:\s*(\S+)", line, re.IGNORECASE)
            if m:
                sitemaps.append(urljoin(robots_url, m.group(1).strip()))
        policy.parser = rp
        policy.sitemaps = sitemaps
        policy.raw_loaded = True
    except Exception as exc:
        policy.error = str(exc)
    return policy


class RateLimiter:
    """Simple polite per-crawler rate limiter."""

    def __init__(self, delay_seconds: float = 0.25) -> None:
        self.delay_seconds = max(0.0, delay_seconds)
        self._last_request_at: float = 0.0

    def wait(self) -> None:
        if self.delay_seconds <= 0:
            return
        now = time.monotonic()
        elapsed = now - self._last_request_at
        if elapsed < self.delay_seconds:
            time.sleep(self.delay_seconds - elapsed)
        self._last_request_at = time.monotonic()


def sanitize_headers(headers: dict[str, str]) -> dict[str, str]:
    """Redact sensitive headers before persisting or logging."""
    clean: dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in SENSITIVE_HEADER_KEYS:
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


def sanitize_untrusted_text(text: str | None, max_len: int = 500) -> str:
    """Normalize whitespace and bound untrusted text extracted from crawled pages."""
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def is_safe_interactive_control(
    tag: str,
    input_type: str | None = None,
    text: str | None = None,
    href: str | None = None,
) -> tuple[bool, str | None]:
    """Determine if an interactive control is safe to probe without side effects."""
    t_lower = (text or "").strip().lower()
    type_lower = (input_type or "").strip().lower()

    if tag == "form" or type_lower == "submit":
        return False, "Skipped form submission to prevent side effects"
    if type_lower in SENSITIVE_INPUT_TYPES:
        return False, "Skipped sensitive input field"
    dangerous_keywords: Iterable[str] = (
        "delete",
        "remove",
        "purchase",
        "buy",
        "checkout",
        "pay ",
        "submit",
        "send message",
        "sign up",
        "register",
        "logout",
        "log out",
    )
    if any(kw in t_lower for kw in dangerous_keywords):
        return False, f"Skipped potentially consequential action ({t_lower})"
    if href and (href.startswith("mailto:") or href.startswith("tel:")):
        return False, "Skipped external protocol link"
    return True, None
