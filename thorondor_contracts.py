from typing import Literal

THORONDOR_VERSION = "0.0.0"
MAX_FETCH_URLS = 4
MAX_FETCH_URL_BYTES = 8192
FETCH_CAPABILITIES = (
    "markdown",
    "javascript",
    "links",
    "metadata",
    "raw_html",
    "pdf",
    "document",
)
FetchCapability = Literal[
    "markdown",
    "javascript",
    "links",
    "metadata",
    "raw_html",
    "pdf",
    "document",
]
SearchTopic = Literal["general", "code", "science"]
DEFAULT_FETCH_CAPABILITIES = ("markdown", "javascript", "links", "metadata")
DEFAULT_MAX_REQUEST_BODY_BYTES = 32768
DEFAULT_MAX_RESPONSE_BODY_BYTES = 2097152
DEFAULT_SEARCH_ROUTE_DEADLINE_S = 150.0
DEFAULT_FETCH_ROUTE_DEADLINE_S = 60.0
DEFAULT_MAP_ROUTE_DEADLINE_S = 90.0
DEFAULT_SITE_CRAWL_ROUTE_DEADLINE_S = 120.0
DEFAULT_DISCOVERY_STAGE_DEADLINE_S = 30.0
DEFAULT_CHUNK_STAGE_DEADLINE_S = 45.0
DEFAULT_RERANK_STAGE_DEADLINE_S = 45.0
DEFAULT_MAX_INFLIGHT_SEARCHES = 4
DEFAULT_MAX_INFLIGHT_FETCHES = 8
DEFAULT_MAX_INFLIGHT_MAPS = 4
DEFAULT_MAX_INFLIGHT_CRAWLS = 2
DEFAULT_ADMISSION_WAIT_S = 30.0
DEFAULT_ADMISSION_RETRY_AFTER_S = 1
DEFAULT_MAX_INTERNAL_FANOUT = 20
DEFAULT_MAX_CONTENT_BYTES = 262144
DEFAULT_CHUNK_CONCURRENCY = 4
DEFAULT_CRAWL_CONCURRENCY = 12
DEFAULT_CRAWL_PER_HOST_CONCURRENCY = 3
RESOURCE_POLICY_SUMMARY = (
    "Server-configured shared byte limits, route and stage deadlines, process-wide "
    "admission slots, per-host crawl limits, and internal fan-out caps apply."
)
SEARCH_TOOL_DESCRIPTION = (
    "Search the live web and return source-cited evidence passages. Use for current or "
    "external information that requires verification. search_profile selects quick, "
    "research, or deep bounded search. "
    "topic adds the sources of one field: code for programming questions, science for "
    "scientific or encyclopedic ones; keep the default general for everything else. "
    "include_raw_markdown adds source Markdown when exact source context is needed."
)
FETCH_TOOL_DESCRIPTION = (
    "Fetch bounded live evidence from known URLs. Returns typed per-URL outcomes, "
    "retryability, final URL, status, content type, bounded metadata and links, and "
    "untrusted provenance. Raw HTML is returned only when explicitly requested."
)
MAP_TOOL_DESCRIPTION = (
    "Discover a bounded, robots-aware URL map for one site. Uses sitemaps first and "
    "link traversal when enabled; returns explicit per-URL admission outcomes."
)
CRAWL_TOOL_DESCRIPTION = (
    "Crawl a small, bounded part of one site and return typed page evidence. Uses the "
    "same robots, scope, sitemap, safety, deadline, and politeness policy as web_map."
)
