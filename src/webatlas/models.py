"""Pydantic data models for WebAtlas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ExecutionMode(str, Enum):
    QUICK = "quick"
    DEEP = "deep"
    PAGE = "page"
    DESIGN = "design"
    FUNCTIONAL = "functional"
    REDESIGN = "redesign"
    COMPARE = "compare"


class DiscoveryStatus(str, Enum):
    CONFIRMED = "confirmed"
    INFERRED = "inferred"
    REDIRECTED = "redirected"
    DUPLICATE = "duplicate"
    BROKEN = "broken"
    INACCESSIBLE = "inaccessible"
    ORPHAN = "orphan"
    QUERY_VARIATION = "query_variation"
    ANCHOR = "anchor"
    SKIPPED = "skipped"
    EXCLUDED = "excluded"


class AnalysisStatus(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ViewportSpec(BaseModel):
    name: str
    width: int
    height: int


DEFAULT_VIEWPORTS: list[ViewportSpec] = [
    ViewportSpec(name="desktop", width=1440, height=900),
    ViewportSpec(name="tablet", width=768, height=1024),
    ViewportSpec(name="mobile", width=390, height=844),
]


class CrawlConfig(BaseModel):
    target_url: str
    mode: ExecutionMode = ExecutionMode.REDESIGN
    max_depth: int = 3
    max_pages: int = 30
    allowed_domains: list[str] = Field(default_factory=list)
    excluded_patterns: list[str] = Field(default_factory=list)
    allowed_patterns: list[str] = Field(default_factory=list)
    viewports: list[ViewportSpec] = Field(default_factory=lambda: list(DEFAULT_VIEWPORTS))
    output_dir: str = "webatlas-output"
    request_timeout: float = 15.0
    max_retries: int = 2
    rate_limit_seconds: float = 0.25
    respect_robots_txt: bool = True
    use_browser: bool = True
    capture_screenshots: bool = True
    compare_target: str | None = None
    auth_headers: dict[str, str] = Field(default_factory=dict, repr=False)


class Evidence(BaseModel):
    source_url: str | None = None
    selector: str | None = None
    screenshot: str | None = None
    snippet: str | None = None
    discovery_method: str = "static_html"
    verification_status: str = "observed"
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class MediaItem(BaseModel):
    type: str = "image"
    src: str | None = None
    alt: str | None = None


class CTAItem(BaseModel):
    label: str
    href: str | None = None
    style_hint: str | None = None


class RouteRecord(BaseModel):
    id: str
    url: str
    normalized_path: str
    canonical_url: str | None = None
    discovery_status: DiscoveryStatus
    discovery_methods: list[str] = Field(default_factory=list)
    http_status: int | None = None
    redirect_target: str | None = None
    duplicate_of: str | None = None
    pattern: str | None = None
    template: str | None = None
    depth: int = 0
    page_type: str | None = None
    analyzed: bool = False
    title: str | None = None
    source_urls: list[str] = Field(default_factory=list)
    notes: str | None = None


class SectionRecord(BaseModel):
    id: str
    name: str
    section_type: str = "custom"
    order: int
    purpose: str
    heading: str | None = None
    subheading: str | None = None
    content_summary: str | None = None
    descriptions: list[str] = Field(default_factory=list)
    elements: list[str] = Field(default_factory=list)
    images_and_media: list[MediaItem] = Field(default_factory=list)
    ctas: list[CTAItem] = Field(default_factory=list)
    ui_components: list[str] = Field(default_factory=list)
    layout_structure: str | None = None
    background_and_styling: str | None = None
    interactive_elements: list[str] = Field(default_factory=list)
    interactions: list[str] = Field(default_factory=list)
    evidence: Evidence


class HeadingHierarchy(BaseModel):
    h1: list[str] = Field(default_factory=list)
    h2: list[str] = Field(default_factory=list)
    h3: list[str] = Field(default_factory=list)


class SEOMetadata(BaseModel):
    title: str | None = None
    meta_description: str | None = None
    canonical_url: str | None = None
    headings: HeadingHierarchy = Field(default_factory=HeadingHierarchy)
    open_graph: dict[str, str] = Field(default_factory=dict)
    structured_data: list[dict[str, Any]] = Field(default_factory=list)
    image_alt_coverage: dict[str, int] = Field(
        default_factory=lambda: {"total": 0, "with_alt": 0, "missing_alt": 0}
    )
    internal_links_count: int = 0
    external_links_count: int = 0


class ViewportAuditResult(BaseModel):
    viewport: str
    width: int
    height: int
    status: str = "skipped"  # passed | failed | inconclusive | skipped
    failure_category: str | None = None
    readiness_fallback_used: bool = False
    horizontal_overflow: bool | None = None
    scroll_width: int | None = None
    inner_width: int | None = None
    hidden_sections_count: int | None = None
    mobile_nav_detected: bool | None = None
    screenshot_path: str | None = None
    error: str | None = None


class PageRecord(BaseModel):
    id: str
    route: str
    url: str
    page_type: str = "other"
    title: str | None = None
    discovery_status: str = "confirmed"
    analysis_status: AnalysisStatus = AnalysisStatus.COMPLETE
    http_status: int | None = None
    rendered_with_browser: bool = False
    sections: list[SectionRecord] = Field(default_factory=list)
    shared_components: list[str] = Field(default_factory=list)
    seo: SEOMetadata = Field(default_factory=SEOMetadata)
    accessibility: dict[str, Any] = Field(default_factory=dict)
    viewports: dict[str, ViewportAuditResult] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class InteractionRecord(BaseModel):
    id: str
    element_name: str
    element_type: str
    page: str
    section: str | None = None
    trigger: str
    observed_behavior: str
    destination_or_state: str | None = None
    status: str = "unverified"  # verified | failed | blocked | unsupported | unverified
    verified: bool = False
    safety_skipped: bool = False
    blocker: str | None = None
    keyboard_tested: bool = False
    keyboard_result: str | None = None
    evidence: Evidence


class CoverageReport(BaseModel):
    discovered_urls: int = 0
    analyzed_pages: int = 0
    failed_pages: int = 0
    skipped_pages: int = 0
    skipped_queued_urls: int = 0
    excluded_routes: int = 0
    inferred_routes: int = 0
    redirects: int = 0
    duplicates: int = 0
    inaccessible_routes: int = 0
    incomplete_pages: int = 0
    coverage_ratio: float = 0.0
    coverage_complete: bool = True
    by_page_type: dict[str, dict[str, int]] = Field(default_factory=dict)
    by_template: dict[str, dict[str, Any]] = Field(default_factory=dict)
    representative_uninspected_pages: list[dict[str, str]] = Field(default_factory=list)
    viewports_inspected: list[str] = Field(default_factory=list)
    viewport_failures: list[str] = Field(default_factory=list)


class WebsiteBlueprint(BaseModel):
    schema_version: str = "1.0.0"
    target_url: str
    mode: ExecutionMode
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    browser_available: bool = False
    coverage: CoverageReport = Field(default_factory=CoverageReport)
    routes: list[RouteRecord] = Field(default_factory=list)
    pages: list[PageRecord] = Field(default_factory=list)
    navigation_map: dict[str, Any] = Field(default_factory=dict)
    component_inventory: dict[str, Any] = Field(default_factory=dict)
    design_system: dict[str, Any] = Field(default_factory=dict)
    interactions: list[InteractionRecord] = Field(default_factory=list)
    redesign_intelligence: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
