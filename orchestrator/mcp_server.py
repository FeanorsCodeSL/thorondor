"""MCP web_search tool for Thorondor."""
import json
import os
from collections.abc import Mapping
from typing import Literal

from mcp.server.caching import CACHEABLE_METHODS, CacheHint
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ValidationError
from thorondor_contracts import (
    CRAWL_TOOL_DESCRIPTION,
    FETCH_TOOL_DESCRIPTION,
    MAP_TOOL_DESCRIPTION,
    SEARCH_TOOL_DESCRIPTION,
    THORONDOR_VERSION,
    FetchCapability,
    SearchTopic,
    StructuredFormat,
    TargetWatch,
)
from thorondor_mcp import (
    MCPRequestValidationError,
    tool_annotations,
    unknown_tool_middleware,
    wrap_mcp_tool,
)

from .fetch_pipeline import run_fetch
from .models import (
    CrawlRequest,
    FetchRequest,
    MapRequest,
    QueryPolicy,
    SearchRequest,
    SitemapPolicy,
)
from .pipeline import PipelineDeps, SearchDependencyUnavailable, run_search
from .resource_policy import CapacityUnavailable, RouteDeadlineExceeded
from .site_pipeline import run_crawl, run_map

PathPatterns = list[str]

DEFAULT_MCP_ALLOWED_HOSTS = (
    "127.0.0.1:*",
    "localhost:*",
    "[::1]:*",
    "thorondor:*",
    "orchestrator:*",
)
DEFAULT_MCP_ALLOWED_ORIGINS = (
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://[::1]:*",
    "http://thorondor:*",
    "http://orchestrator:*",
)


def _csv_env(name: str, default: tuple[str, ...]) -> list[str]:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return list(default)
    return [part.strip() for part in raw.split(",") if part.strip()]


mcp = MCPServer(
    "thorondor",
    version=THORONDOR_VERSION,
    cache_hints={method: CacheHint() for method in CACHEABLE_METHODS},
)
mcp.middleware.append(unknown_tool_middleware(mcp.list_tools))
deps_override: PipelineDeps | None = None
def set_deps(deps: PipelineDeps) -> None:
    global deps_override
    deps_override = deps


def _get_deps() -> PipelineDeps:
    if deps_override is not None:
        return deps_override
    from .app import get_deps

    return get_deps()


def _operation_error(
    exc: CapacityUnavailable | RouteDeadlineExceeded,
) -> dict[str, object]:
    if isinstance(exc, CapacityUnavailable):
        return {
            "error": "capacity_unavailable",
            "status_code": 429,
            "route": exc.route,
            "retry_after_s": exc.retry_after_s,
        }
    return {
        "error": exc.reason,
        "status_code": 504,
        "route": exc.route,
    }


def _request_limit_error(
    payload: Mapping[str, object], deps: PipelineDeps
) -> dict[str, object] | None:
    size = len(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    max_bytes = deps.resource_policy.max_request_body_bytes
    if size <= max_bytes:
        return None
    return {
        "error": "request_body_too_large",
        "status_code": 413,
        "max_bytes": max_bytes,
    }


def _bounded_response(response: BaseModel, deps: PipelineDeps) -> dict[str, object]:
    if (
        len(response.model_dump_json().encode("utf-8"))
        > deps.resource_policy.max_response_body_bytes
    ):
        return {"error": "response_body_too_large", "status_code": 500}
    return response.model_dump(mode="json")


async def web_search(
    query: str,
    search_profile: Literal["quick", "research", "deep"] | None = None,
    token_budget: int | None = None,
    max_urls: int | None = None,
    freshness: Literal["day", "week", "month", "year"] | None = None,
    domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    decompose: bool | None = None,
    max_passages: int | None = None,
    include_raw_markdown: bool | None = None,
    topic: SearchTopic | None = None,
) -> dict[str, object]:
    """Search the live web and return source-cited evidence passages.

    Use for current or external information that requires verification.
    search_profile selects quick, research, or deep bounded search. decompose
    controls query expansion. topic adds the sources of one field: code for
    programming questions, science for scientific or encyclopedic ones; keep
    the default general for everything else. include_raw_markdown adds source
    Markdown when exact source context is needed.
    """
    request_data = {
        "query": query,
        "search_profile": search_profile,
        "token_budget": token_budget,
        "max_urls": max_urls,
        "freshness": freshness,
        "domains": domains,
        "exclude_domains": exclude_domains,
        "decompose": decompose,
        "max_passages": max_passages,
        "include_raw_markdown": include_raw_markdown,
        "topic": topic,
    }
    request_data = {key: value for key, value in request_data.items() if value is not None}
    deps = _get_deps()
    if error := _request_limit_error(request_data, deps):
        return error
    try:
        request = SearchRequest(**request_data)
    except ValidationError as exc:
        raise MCPRequestValidationError from exc
    try:
        response = await run_search(request, deps)
    except SearchDependencyUnavailable as exc:
        return {
            "error": exc.reason,
            "status_code": 503,
            "dependency": exc.dependency,
        }
    except (CapacityUnavailable, RouteDeadlineExceeded) as exc:
        return _operation_error(exc)
    return _bounded_response(response, deps)


async def web_fetch(
    urls: list[str],
    capabilities: list[FetchCapability] | None = None,
    structured_formats: list[StructuredFormat] | None = None,
    extraction_schema: dict[str, object] | None = None,
    force_refresh: bool | None = None,
    stale_while_revalidate: bool | None = None,
    watch: TargetWatch | None = None,
) -> dict[str, object]:
    """Fetch evidence from one to four known URLs.

    Use this when an agent already knows the target URLs. Each URL returns a
    typed terminal outcome, retryability, final URL, status, content type,
    bounded metadata and links, and untrusted provenance. Raw HTML is returned
    only when explicitly requested. Server-configured shared byte limits,
    route and stage deadlines, process-wide admission slots, per-host crawl
    limits, and internal fan-out caps apply.

    Args:
        urls: Unique HTTP or HTTPS targets to fetch.
        capabilities: Required output capabilities. Omit for Markdown,
            JavaScript rendering, links, and metadata. Unsupported capability
            combinations fail closed per URL.
        structured_formats: Optional source-addressed structured profiles.
        extraction_schema: Required bounded schema for json_schema extraction.

    Returns:
        The versioned `thorondor.fetch.v1` envelope with bounded per-URL
        results and aggregate terminal-outcome counts.
    """
    request_data = {
        "urls": urls,
        "capabilities": capabilities,
        "structured_formats": structured_formats,
        "extraction_schema": extraction_schema,
        "force_refresh": force_refresh,
        "stale_while_revalidate": stale_while_revalidate,
        "watch": watch.model_dump() if watch is not None else None,
    }
    request_data = {key: value for key, value in request_data.items() if value is not None}
    deps = _get_deps()
    if error := _request_limit_error(request_data, deps):
        return error
    try:
        request = FetchRequest(**request_data)
    except ValidationError as exc:
        raise MCPRequestValidationError from exc
    try:
        response = await run_fetch(request, deps)
    except (CapacityUnavailable, RouteDeadlineExceeded) as exc:
        return _operation_error(exc)
    return _bounded_response(response, deps)


async def web_map(
    url: str,
    sitemap: SitemapPolicy | None = None,
    max_depth: int | None = None,
    max_pages: int | None = None,
    max_discovered_urls: int | None = None,
    include_parent_paths: bool | None = None,
    include_subdomains: bool | None = None,
    include_paths: PathPatterns | None = None,
    exclude_paths: PathPatterns | None = None,
    query_parameters: QueryPolicy | None = None,
    allowed_file_extensions: list[str] | None = None,
    include_search: bool | None = None,
) -> dict[str, object]:
    """Discover a bounded, robots-aware URL map for one site."""
    request_data = {
        "url": url,
        "sitemap": sitemap,
        "max_depth": max_depth,
        "max_pages": max_pages,
        "max_discovered_urls": max_discovered_urls,
        "include_parent_paths": include_parent_paths,
        "include_subdomains": include_subdomains,
        "include_paths": include_paths,
        "exclude_paths": exclude_paths,
        "query_parameters": query_parameters,
        "allowed_file_extensions": allowed_file_extensions,
        "include_search": include_search,
    }
    request_data = {key: value for key, value in request_data.items() if value is not None}
    deps = _get_deps()
    if error := _request_limit_error(request_data, deps):
        return error
    try:
        request = MapRequest(**request_data)
    except ValidationError as exc:
        raise MCPRequestValidationError from exc
    try:
        response = await run_map(request, deps)
    except (CapacityUnavailable, RouteDeadlineExceeded) as exc:
        return _operation_error(exc)
    return _bounded_response(response, deps)


async def web_crawl(
    url: str,
    sitemap: SitemapPolicy | None = None,
    max_depth: int | None = None,
    max_pages: int | None = None,
    max_discovered_urls: int | None = None,
    include_parent_paths: bool | None = None,
    include_subdomains: bool | None = None,
    include_paths: PathPatterns | None = None,
    exclude_paths: PathPatterns | None = None,
    query_parameters: QueryPolicy | None = None,
    allowed_file_extensions: list[str] | None = None,
    include_search: bool | None = None,
    capabilities: list[FetchCapability] | None = None,
    structured_formats: list[StructuredFormat] | None = None,
    extraction_schema: dict[str, object] | None = None,
) -> dict[str, object]:
    """Crawl a small, bounded part of one site and return typed evidence."""
    request_data = {
        "url": url,
        "sitemap": sitemap,
        "max_depth": max_depth,
        "max_pages": max_pages,
        "max_discovered_urls": max_discovered_urls,
        "include_parent_paths": include_parent_paths,
        "include_subdomains": include_subdomains,
        "include_paths": include_paths,
        "exclude_paths": exclude_paths,
        "query_parameters": query_parameters,
        "allowed_file_extensions": allowed_file_extensions,
        "include_search": include_search,
        "capabilities": capabilities,
        "structured_formats": structured_formats,
        "extraction_schema": extraction_schema,
    }
    request_data = {key: value for key, value in request_data.items() if value is not None}
    deps = _get_deps()
    if error := _request_limit_error(request_data, deps):
        return error
    try:
        request = CrawlRequest(**request_data)
    except ValidationError as exc:
        raise MCPRequestValidationError from exc
    try:
        response = await run_crawl(request, deps)
    except (CapacityUnavailable, RouteDeadlineExceeded) as exc:
        return _operation_error(exc)
    return _bounded_response(response, deps)


def _max_mcp_response_bytes() -> int:
    return _get_deps().resource_policy.max_response_body_bytes


for _tool_name, _tool_fn, _tool_description in (
    ("web_search", web_search, SEARCH_TOOL_DESCRIPTION),
    ("web_fetch", web_fetch, FETCH_TOOL_DESCRIPTION),
    ("web_map", web_map, MAP_TOOL_DESCRIPTION),
    ("web_crawl", web_crawl, CRAWL_TOOL_DESCRIPTION),
):
    mcp.add_tool(
        wrap_mcp_tool(_tool_fn, _max_mcp_response_bytes),
        name=_tool_name,
        description=_tool_description,
        annotations=tool_annotations(_tool_name),
    )


mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=_csv_env("MCP_ALLOWED_HOSTS", DEFAULT_MCP_ALLOWED_HOSTS),
        allowed_origins=_csv_env("MCP_ALLOWED_ORIGINS", DEFAULT_MCP_ALLOWED_ORIGINS),
    ),
)


def main() -> None:
    from thorondor_cli.mcp_proxy import main as run_relay

    run_relay()
