"""The production object behind each pipeline seam, built from the settings."""
from collections.abc import Awaitable, Callable
from functools import partial
from importlib import import_module
from importlib.metadata import version

from .assembly import ResultAssemblerImpl
from .chunking.cluster_semantic import ClusterSemanticChunker
from .chunking.embedding_client import EmbeddingClient
from .chunking.service import InProcessSemanticChunker
from .chunking.strategies import resolve_strategy
from .clients.browser_discovery import BrowserDiscovery
from .clients.crawl4ai_client import Crawl4aiExtractor
from .clients.reranker_client import RerankerClient
from .clients.searxng_client import SearxngDiscovery
from .interfaces import DiscoveryBackup
from .markdown_cleaner import MarkdownCleanerImpl
from .normalize import canonical_host, host_for
from .pipeline import PipelineDeps
from .politeness import HostPoliteness
from .prefilter import CandidatePrefilterImpl
from .resource_policy import ResourcePolicy, RuntimeAdmission
from .robots_policy import RobotsCache
from .selection import SelectionPolicyImpl
from .settings import Settings
from .source_schedule import BROWSER_SOURCE, SourceSchedule, configured_sources
from .types import DiscoveryResult
from .url_safety import filter_safe_discovery_results_async, is_safe_crawl_url_async


def _operator_domain_allows(url: str, settings: Settings) -> bool:
    host = host_for(url)
    if not host:
        return False
    blocked = {canonical_host(value) for value in settings.domain_blocklist}
    if any(host == value or host.endswith(f".{value}") for value in blocked if value):
        return False
    if not settings.allowlist_only:
        return True
    allowed = {canonical_host(value) for value in settings.domain_allowlist}
    return any(host == value or host.endswith(f".{value}") for value in allowed if value)


async def _discovery_url_safety(
    settings: Settings,
    results: list[DiscoveryResult],
) -> list[DiscoveryResult]:
    return await filter_safe_discovery_results_async(
        results,
        settings.url_safety_policy,
        settings.crawl_concurrency,
    )


async def _crawl_url_safety(settings: Settings, url: str) -> bool:
    if not _operator_domain_allows(url, settings):
        return False
    return await is_safe_crawl_url_async(url, settings.url_safety_policy)


async def _result_page_url_safety(settings: Settings, url: str) -> bool:
    return await is_safe_crawl_url_async(url, settings.url_safety_policy)


def _discovery(settings: Settings) -> SearxngDiscovery:
    return SearxngDiscovery(
        settings.searxng_url,
        api_key=settings.searxng_api_key,
        timeout_s=settings.discovery_timeout_s,
        config_cache_ttl_s=settings.searxng_config_cache_ttl_s,
    )


def build_source_schedule(settings: Settings) -> SourceSchedule:
    return SourceSchedule(
        settings.discovery_state_path,
        (
            *configured_sources(
                settings.discovery_open_sources,
                settings.discovery_engines,
                settings.discovery_engine_pause_s,
            ),
            *([BROWSER_SOURCE] if settings.discovery_browser_backup_enabled else []),
        ),
        rest_s=settings.discovery_rest_s,
        reservation_s=settings.discovery_timeout_s,
    )


def _extractor(
    settings: Settings,
    url_safety: Callable[[str], Awaitable[bool]],
    *,
    concurrency: int,
    per_host_concurrency: int,
) -> Crawl4aiExtractor:
    return Crawl4aiExtractor(
        settings.crawl4ai_url,
        concurrency=concurrency,
        timeout_s=settings.crawl_timeout_s,
        respect_robots_txt=settings.crawl_respect_robots_txt,
        per_host_concurrency=per_host_concurrency,
        crawler_user_agent=settings.crawler_user_agent,
        url_safety=url_safety,
        api_key=settings.crawl4ai_api_key,
        page_timeout_s=settings.crawl_page_timeout_s,
        max_crawl_response_bytes=settings.max_crawl_response_bytes,
    )


def _discovery_backup(settings: Settings) -> DiscoveryBackup | None:
    if not settings.discovery_browser_backup_enabled:
        return None
    return BrowserDiscovery(
        _extractor(
            settings,
            partial(_result_page_url_safety, settings),
            concurrency=1,
            per_host_concurrency=1,
        )
    )


def _markdown_cleaner(settings: Settings) -> MarkdownCleanerImpl:
    try:
        trafilatura = import_module("trafilatura")
        extractor_version = version("trafilatura")
    except ImportError as exc:
        raise RuntimeError("trafilatura is required for markdown cleaning") from exc
    return MarkdownCleanerImpl(
        extractor=trafilatura.extract,
        extractor_name="trafilatura",
        extractor_version=extractor_version,
        favor_recall=settings.markdown_extractor_favor_recall,
        include_comments=settings.markdown_extractor_include_comments,
        include_tables=settings.markdown_extractor_include_tables,
    )


def _chunker(settings: Settings) -> InProcessSemanticChunker:
    params = resolve_strategy(settings.chunker_default_strategy_version)
    embedder = EmbeddingClient(
        endpoint=settings.embedding_endpoint,
        model=settings.embedding_model,
        batch_size=settings.embedding_batch_size,
        timeout_s=settings.embedding_timeout_s,
        concurrency=settings.embedding_concurrency,
        api_key=settings.embedding_api_key,
    )
    chunker = ClusterSemanticChunker(
        embedder=embedder,
        max_chunk_size=params.max_chunk_tokens,
        min_chunk_size=params.min_chunk_tokens,
        initial_segment_size=params.initial_segment_tokens,
        length_function=params.length_function,
        separators=params.separators,
        max_segments_dp=settings.chunker_max_segments_dp,
        reward_cache_max_size=settings.reward_cache_max_size,
    )
    return InProcessSemanticChunker(
        chunker=chunker,
        concurrency=settings.chunk_concurrency,
        timeout_s=settings.chunk_timeout_s,
        embedder=embedder,
    )


def _reranker(settings: Settings) -> RerankerClient:
    return RerankerClient(
        settings.reranker_endpoint,
        settings.reranker_model,
        settings.reranker_path,
        api_key=settings.reranker_api_key,
        batch_size=settings.reranker_batch_size,
        timeout_s=settings.reranker_timeout_s,
        stage_timeout_s=settings.reranker_stage_timeout_s,
    )


def _profile_defaults(settings: Settings) -> dict[str, dict[str, int]]:
    return {
        name: {
            "token_budget": defaults.token_budget,
            "max_urls": defaults.max_urls,
            "max_passages": defaults.max_passages,
        }
        for name, defaults in settings.search_profiles.items()
    }


def _resource_policy(settings: Settings) -> ResourcePolicy:
    return ResourcePolicy(
        max_request_body_bytes=settings.max_request_body_bytes,
        max_response_body_bytes=settings.max_response_body_bytes,
        search_route_deadline_s=settings.search_route_deadline_s,
        fetch_route_deadline_s=settings.fetch_route_deadline_s,
        map_route_deadline_s=settings.map_route_deadline_s,
        site_crawl_route_deadline_s=settings.site_crawl_route_deadline_s,
        discovery_stage_deadline_s=settings.discovery_timeout_s,
        chunk_stage_deadline_s=settings.chunk_timeout_s,
        rerank_stage_deadline_s=settings.reranker_stage_timeout_s,
        max_inflight_searches=settings.max_inflight_searches,
        max_inflight_fetches=settings.max_inflight_fetches,
        max_inflight_maps=settings.max_inflight_maps,
        max_inflight_crawls=settings.max_inflight_crawls,
        admission_wait_s=settings.admission_wait_s,
        admission_retry_after_s=settings.admission_retry_after_s,
        max_internal_fanout=settings.max_internal_fanout,
        max_content_bytes=settings.max_content_bytes,
        chunk_concurrency=settings.chunk_concurrency,
        crawl_concurrency=settings.crawl_concurrency,
        crawl_per_host_concurrency=settings.crawl_per_host_concurrency,
    )


def _site_politeness(settings: Settings) -> HostPoliteness:
    return HostPoliteness(
        default_delay_s=settings.site_default_delay_s,
        max_jitter_s=settings.site_max_jitter_s,
        max_cooldown_s=settings.site_max_cooldown_s,
    )


def build_deps_from_settings(settings: Settings) -> PipelineDeps:
    markdown_cleaner = _markdown_cleaner(settings)
    crawl_url_safety = partial(_crawl_url_safety, settings)
    resource_policy = _resource_policy(settings)
    return PipelineDeps(
        discovery=_discovery(settings),
        source_schedule=build_source_schedule(settings),
        discovery_backup=_discovery_backup(settings),
        selector=SelectionPolicyImpl(),
        extractor=_extractor(
            settings,
            crawl_url_safety,
            concurrency=settings.crawl_concurrency,
            per_host_concurrency=settings.crawl_per_host_concurrency,
        ),
        markdown_cleaner=markdown_cleaner,
        chunker=_chunker(settings),
        candidate_prefilter=CandidatePrefilterImpl(),
        reranker=_reranker(settings),
        assembler=ResultAssemblerImpl(),
        default_token_budget=settings.default_token_budget,
        default_max_urls=settings.max_urls,
        profile_defaults=_profile_defaults(settings),
        blocklist=settings.domain_blocklist,
        relevance_score_floor=settings.relevance_score_floor,
        evidence_quality_enabled=settings.evidence_quality_enabled,
        domain_allowlist=settings.domain_allowlist,
        allowlist_only=settings.allowlist_only,
        url_safety=partial(_discovery_url_safety, settings),
        crawl_url_safety=crawl_url_safety,
        resource_policy=resource_policy,
        admission=RuntimeAdmission(resource_policy),
        crawler_robots_user_agent=settings.crawler_robots_user_agent,
        robots_cache=RobotsCache(settings.robots_cache_ttl_s),
        site_politeness=_site_politeness(settings),
        site_max_cooldown_s=settings.site_max_cooldown_s,
        max_robots_bytes=settings.max_robots_bytes,
        max_sitemap_bytes=settings.max_sitemap_bytes,
        max_sitemap_entries=settings.max_sitemap_entries,
        max_sitemap_documents=settings.max_sitemap_documents,
        mcp_allowed_hosts=settings.mcp_allowed_hosts,
        mcp_allowed_origins=settings.mcp_allowed_origins,
    )
