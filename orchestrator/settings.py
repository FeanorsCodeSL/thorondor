"""Environment-driven configuration for the orchestrator."""
import ipaddress
import math
import os
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from .chunking.strategies import registered_strategies
from .models import (
    MAX_SELECTED_URLS,
    MAX_SITE_DISCOVERED_URLS,
    MAX_TOKEN_BUDGET,
)
from .resource_policy import ResourcePolicy
from .url_safety import UrlSafetyPolicy

MAX_CRAWL_CONCURRENCY = 20
CRAWLER_ROBOTS_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9._-]*")
CRAWLER_CONTACT_URL = re.compile(r"https?://[^\s()<>]+")


def _required(name: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Required environment variable {name} is not set")
    return value.strip()


def _configured_optional(name: str) -> str | None:
    if name not in os.environ:
        raise RuntimeError(f"Required environment variable {name} is not set")
    value = os.environ[name]
    return value.strip() if value.strip() else None


def _int_env(name: str) -> int:
    return int(_required(name))


def _float_env(name: str) -> float:
    value = float(_required(name))
    if not math.isfinite(value):
        raise RuntimeError(f"{name} must be a finite number")
    return value


def _bool_env(name: str) -> bool:
    raw = _required(name).lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be a boolean value")


def _set_env(name: str) -> set[str]:
    if name not in os.environ:
        raise RuntimeError(f"Required environment variable {name} is not set")
    raw = os.environ[name]
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def _tuple_env(name: str) -> tuple[str, ...]:
    if name not in os.environ:
        raise RuntimeError(f"Required environment variable {name} is not set")
    return tuple(part.strip().lower() for part in os.environ[name].split(",") if part.strip())


def _required_csv_env(name: str) -> tuple[str, ...]:
    raw = _required(name)
    parts = [part.strip() for part in raw.split(",")]
    if any(not part for part in parts):
        raise RuntimeError(f"{name} must not contain blank entries")
    return tuple(parts)


def _float_tuple_env(name: str) -> tuple[float, ...]:
    try:
        values = tuple(float(part) for part in _required(name).split(","))
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a list of numbers") from exc
    if not all(math.isfinite(value) for value in values):
        raise RuntimeError(f"{name} must contain only finite numbers")
    return values


def _ip_set_env(name: str) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    return {ipaddress.ip_address(value) for value in _set_env(name)}


def _ipv6_networks_env(name: str) -> list[ipaddress.IPv6Network]:
    networks = [ipaddress.ip_network(value, strict=False) for value in _set_env(name)]
    invalid = [str(network) for network in networks if network.version != 6]
    if invalid:
        raise RuntimeError(f"{name} must contain only IPv6 networks: {', '.join(invalid)}")
    return [network for network in networks if isinstance(network, ipaddress.IPv6Network)]


def _has_contact_url(user_agent: str) -> bool:
    for candidate in CRAWLER_CONTACT_URL.findall(user_agent):
        parsed = urlparse(candidate)
        if parsed.scheme in {"http", "https"} and parsed.hostname:
            return True
    return False


@dataclass(frozen=True)
class SearchProfileDefaults:
    token_budget: int
    max_urls: int
    max_passages: int

    def __post_init__(self) -> None:
        if self.token_budget < 1:
            raise RuntimeError("search profile token_budget must be >= 1")
        if self.max_urls < 1:
            raise RuntimeError("search profile max_urls must be >= 1")
        if self.max_passages < 1:
            raise RuntimeError("search profile max_passages must be >= 1")
        if self.max_urls > MAX_SELECTED_URLS:
            raise RuntimeError(
                f"search profile max_urls must be <= {MAX_SELECTED_URLS}"
            )


@dataclass(frozen=True)
class Settings:
    log_level: str
    searxng_url: str
    crawl4ai_url: str
    chunker_default_strategy_version: str
    chunker_max_segments_dp: int
    reward_cache_max_size: int
    embedding_endpoint: str
    embedding_model: str
    embedding_api_key: str | None
    embedding_batch_size: int
    embedding_concurrency: int
    embedding_timeout_s: float
    reranker_endpoint: str
    reranker_model: str
    reranker_path: str
    reranker_batch_size: int
    reranker_timeout_s: int
    reranker_stage_timeout_s: float
    relevance_score_floor: float
    evidence_quality_enabled: bool
    max_urls: int
    crawl_concurrency: int
    crawl_timeout_s: int
    default_token_budget: int
    domain_blocklist: set[str]
    domain_allowlist: set[str]
    allowlist_only: bool
    crawl_respect_robots_txt: bool
    crawl_per_host_concurrency: int
    crawl_page_timeout_s: int
    crawler_user_agent: str
    crawler_robots_user_agent: str
    searxng_api_key: str | None
    crawl4ai_api_key: str | None
    reranker_api_key: str | None
    markdown_extractor_favor_recall: bool
    markdown_extractor_include_comments: bool
    markdown_extractor_include_tables: bool
    max_request_body_bytes: int
    max_response_body_bytes: int
    search_route_deadline_s: float
    fetch_route_deadline_s: float
    map_route_deadline_s: float
    site_crawl_route_deadline_s: float
    discovery_timeout_s: float
    searxng_config_cache_ttl_s: float
    discovery_open_sources: tuple[str, ...]
    discovery_engines: tuple[str, ...]
    discovery_engine_pause_s: float
    discovery_rest_s: tuple[float, ...]
    discovery_state_path: str
    discovery_browser_backup_enabled: bool
    chunk_timeout_s: float
    max_inflight_searches: int
    max_inflight_fetches: int
    max_inflight_maps: int
    max_inflight_crawls: int
    admission_wait_s: float
    admission_retry_after_s: int
    max_internal_fanout: int
    max_content_bytes: int
    max_crawl_response_bytes: int
    chunk_concurrency: int
    site_default_delay_s: float
    site_max_jitter_s: float
    site_max_cooldown_s: int
    robots_cache_ttl_s: int
    max_robots_bytes: int
    max_sitemap_bytes: int
    max_sitemap_entries: int
    max_sitemap_documents: int
    search_profiles: dict[str, SearchProfileDefaults]
    url_safety_policy: UrlSafetyPolicy
    mcp_allowed_hosts: tuple[str, ...]
    mcp_allowed_origins: tuple[str, ...]

    def _validate_crawler_identity(self) -> None:
        if not 1 <= self.crawl_concurrency <= MAX_CRAWL_CONCURRENCY:
            raise RuntimeError(f"CRAWL_CONCURRENCY must be between 1 and {MAX_CRAWL_CONCURRENCY}")
        if self.crawl_per_host_concurrency < 1:
            raise RuntimeError("CRAWL_PER_HOST_CONCURRENCY must be >= 1")
        if self.crawl_page_timeout_s < 1:
            raise RuntimeError("CRAWL_PAGE_TIMEOUT_S must be >= 1")
        if self.crawl_timeout_s < 2:
            raise RuntimeError("CRAWL_TIMEOUT_S must be >= 2")
        if self.max_crawl_response_bytes < 1:
            raise RuntimeError("MAX_CRAWL_RESPONSE_BYTES must be >= 1")
        if "\r" in self.crawler_user_agent or "\n" in self.crawler_user_agent:
            raise RuntimeError("CRAWLER_USER_AGENT must not contain newline characters")
        if not _has_contact_url(self.crawler_user_agent):
            raise RuntimeError("CRAWLER_USER_AGENT must contain an http or https contact URL")
        if not CRAWLER_ROBOTS_TOKEN.fullmatch(self.crawler_robots_user_agent):
            raise RuntimeError("CRAWLER_ROBOTS_USER_AGENT must be a robots user-agent token")
        if self.crawler_robots_user_agent.casefold() not in self.crawler_user_agent.casefold():
            raise RuntimeError("CRAWLER_ROBOTS_USER_AGENT must appear in CRAWLER_USER_AGENT")

    def _validate_service_limits(self) -> None:
        if self.reranker_batch_size < 1:
            raise RuntimeError("RERANKER_BATCH_SIZE must be >= 1")
        if self.reranker_timeout_s < 1:
            raise RuntimeError("RERANKER_TIMEOUT_S must be >= 1")
        if (
            not math.isfinite(self.reranker_stage_timeout_s)
            or self.reranker_stage_timeout_s <= 0
        ):
            raise RuntimeError("RERANKER_STAGE_TIMEOUT_S must be a finite number > 0")
        if self.reranker_stage_timeout_s < self.reranker_timeout_s:
            raise RuntimeError(
                "RERANKER_STAGE_TIMEOUT_S must be >= RERANKER_TIMEOUT_S"
            )
        if not math.isfinite(self.relevance_score_floor):
            raise RuntimeError("RELEVANCE_SCORE_FLOOR must be a finite number")
        if not 1 <= self.default_token_budget <= MAX_TOKEN_BUDGET:
            raise RuntimeError(
                f"DEFAULT_TOKEN_BUDGET must be between 1 and {MAX_TOKEN_BUDGET}"
            )
        if not 1 <= self.max_urls <= MAX_SELECTED_URLS:
            raise RuntimeError(
                f"MAX_URLS must be between 1 and {MAX_SELECTED_URLS}"
            )

    def _validate_resource_policy(self) -> None:
        try:
            ResourcePolicy(
                max_request_body_bytes=self.max_request_body_bytes,
                max_response_body_bytes=self.max_response_body_bytes,
                search_route_deadline_s=self.search_route_deadline_s,
                fetch_route_deadline_s=self.fetch_route_deadline_s,
                map_route_deadline_s=self.map_route_deadline_s,
                site_crawl_route_deadline_s=self.site_crawl_route_deadline_s,
                discovery_stage_deadline_s=self.discovery_timeout_s,
                chunk_stage_deadline_s=self.chunk_timeout_s,
                rerank_stage_deadline_s=self.reranker_stage_timeout_s,
                max_inflight_searches=self.max_inflight_searches,
                max_inflight_fetches=self.max_inflight_fetches,
                max_inflight_maps=self.max_inflight_maps,
                max_inflight_crawls=self.max_inflight_crawls,
                admission_wait_s=self.admission_wait_s,
                admission_retry_after_s=self.admission_retry_after_s,
                max_internal_fanout=self.max_internal_fanout,
                max_content_bytes=self.max_content_bytes,
                chunk_concurrency=self.chunk_concurrency,
                crawl_concurrency=self.crawl_concurrency,
                crawl_per_host_concurrency=self.crawl_per_host_concurrency,
            )
        except ValueError as exc:
            raise RuntimeError(str(exc)) from exc
        required_fanout = max(
            self.max_urls,
            self.crawl_concurrency,
            self.chunk_concurrency,
            *(profile.max_urls for profile in self.search_profiles.values()),
        )
        if self.max_internal_fanout < required_fanout:
            raise RuntimeError(
                "MAX_INTERNAL_FANOUT must cover URL, crawl, chunk, and profile limits"
            )

    def _validate_site_limits(self) -> None:
        if (
            not math.isfinite(self.site_default_delay_s)
            or self.site_default_delay_s < 0
        ):
            raise RuntimeError("SITE_DEFAULT_DELAY_S must be >= 0")
        if not math.isfinite(self.site_max_jitter_s) or self.site_max_jitter_s < 0:
            raise RuntimeError("SITE_MAX_JITTER_S must be >= 0")
        if self.site_max_cooldown_s < 1:
            raise RuntimeError("SITE_MAX_COOLDOWN_S must be >= 1")
        if not 1 <= self.robots_cache_ttl_s <= 86400:
            raise RuntimeError("ROBOTS_CACHE_TTL_S must be between 1 and 86400")
        for name, value in (
            ("MAX_ROBOTS_BYTES", self.max_robots_bytes),
            ("MAX_SITEMAP_BYTES", self.max_sitemap_bytes),
            ("MAX_SITEMAP_ENTRIES", self.max_sitemap_entries),
            ("MAX_SITEMAP_DOCUMENTS", self.max_sitemap_documents),
        ):
            if value < 1:
                raise RuntimeError(f"{name} must be >= 1")
        if self.max_robots_bytes > self.max_content_bytes:
            raise RuntimeError("MAX_ROBOTS_BYTES must not exceed MAX_CONTENT_BYTES")
        if self.max_sitemap_bytes > self.max_content_bytes:
            raise RuntimeError("MAX_SITEMAP_BYTES must not exceed MAX_CONTENT_BYTES")
        if self.max_sitemap_entries > MAX_SITE_DISCOVERED_URLS:
            raise RuntimeError(
                f"MAX_SITEMAP_ENTRIES must not exceed {MAX_SITE_DISCOVERED_URLS}"
            )
        if self.max_sitemap_documents > self.max_internal_fanout:
            raise RuntimeError(
                "MAX_SITEMAP_DOCUMENTS must not exceed MAX_INTERNAL_FANOUT"
            )

    def _validate_chunking(self) -> None:
        strategies = registered_strategies()
        if self.chunker_default_strategy_version not in strategies:
            raise RuntimeError(
                "CHUNKER_DEFAULT_STRATEGY_VERSION must be one of "
                f"{sorted(strategies)}, got {self.chunker_default_strategy_version!r}"
            )
        if self.chunker_max_segments_dp < 1:
            raise RuntimeError("CHUNKER_MAX_SEGMENTS_DP must be >= 1")
        if self.reward_cache_max_size < 1:
            raise RuntimeError("REWARD_CACHE_MAX_SIZE must be >= 1")
        if self.embedding_batch_size < 1:
            raise RuntimeError("EMBEDDING_BATCH_SIZE must be >= 1")
        if self.embedding_concurrency < 1:
            raise RuntimeError("EMBEDDING_CONCURRENCY must be >= 1")
        if not math.isfinite(self.embedding_timeout_s) or self.embedding_timeout_s <= 0:
            raise RuntimeError("EMBEDDING_TIMEOUT_S must be a finite number > 0")

    def _validate_discovery(self) -> None:
        if (
            not math.isfinite(self.searxng_config_cache_ttl_s)
            or self.searxng_config_cache_ttl_s < 0
        ):
            raise RuntimeError("SEARXNG_CONFIG_CACHE_TTL_S must be a finite number >= 0")
        if (
            not math.isfinite(self.discovery_engine_pause_s)
            or self.discovery_engine_pause_s < 0
        ):
            raise RuntimeError("DISCOVERY_ENGINE_PAUSE_S must be a number >= 0")
        if not all(
            math.isfinite(rest_s) and rest_s > 0 for rest_s in self.discovery_rest_s
        ):
            raise RuntimeError("DISCOVERY_REST_S must contain only numbers > 0")

    def _validate_mcp_transport(self) -> None:
        for name, values in (
            ("MCP_ALLOWED_HOSTS", self.mcp_allowed_hosts),
            ("MCP_ALLOWED_ORIGINS", self.mcp_allowed_origins),
        ):
            if not values or any(not value.strip() for value in values):
                raise RuntimeError(f"{name} must contain at least one non-empty value")

    def __post_init__(self) -> None:
        self._validate_crawler_identity()
        self._validate_service_limits()
        self._validate_chunking()
        self._validate_resource_policy()
        self._validate_site_limits()
        self._validate_discovery()
        self._validate_mcp_transport()


def _load_search_profiles() -> dict[str, SearchProfileDefaults]:
    return {
        profile: SearchProfileDefaults(
            token_budget=_int_env(f"SEARCH_PROFILE_{profile.upper()}_TOKEN_BUDGET"),
            max_urls=_int_env(f"SEARCH_PROFILE_{profile.upper()}_MAX_URLS"),
            max_passages=_int_env(f"SEARCH_PROFILE_{profile.upper()}_MAX_PASSAGES"),
        )
        for profile in ("quick", "research", "deep")
    }


def _load_url_safety_policy() -> UrlSafetyPolicy:
    return UrlSafetyPolicy(
        blocked_ip_categories=_set_env("URL_SAFETY_BLOCKED_IP_CATEGORIES"),
        blocked_special_ips=_ip_set_env("URL_SAFETY_BLOCKED_SPECIAL_IPS"),
        nat64_networks=_ipv6_networks_env("URL_SAFETY_NAT64_NETWORKS"),
        six_to_four_networks=_ipv6_networks_env("URL_SAFETY_SIX_TO_FOUR_NETWORKS"),
        ipv4_compat_networks=_ipv6_networks_env("URL_SAFETY_IPV4_COMPAT_NETWORKS"),
        dns_lookup_timeout_s=_float_env("DNS_LOOKUP_TIMEOUT_S"),
    )


def load_settings() -> Settings:
    return Settings(
        log_level=_required("LOG_LEVEL").upper(),
        searxng_url=_required("SEARXNG_URL"),
        crawl4ai_url=_required("CRAWL4AI_URL"),
        chunker_default_strategy_version=_required("CHUNKER_DEFAULT_STRATEGY_VERSION"),
        chunker_max_segments_dp=_int_env("CHUNKER_MAX_SEGMENTS_DP"),
        reward_cache_max_size=_int_env("REWARD_CACHE_MAX_SIZE"),
        embedding_endpoint=_required("EMBEDDING_ENDPOINT"),
        embedding_model=_required("EMBEDDING_MODEL"),
        embedding_api_key=_configured_optional("EMBEDDING_API_KEY"),
        embedding_batch_size=_int_env("EMBEDDING_BATCH_SIZE"),
        embedding_concurrency=_int_env("EMBEDDING_CONCURRENCY"),
        embedding_timeout_s=_float_env("EMBEDDING_TIMEOUT_S"),
        reranker_endpoint=_required("RERANKER_ENDPOINT"),
        reranker_model=_required("RERANKER_MODEL"),
        reranker_path=_required("RERANKER_PATH"),
        reranker_batch_size=_int_env("RERANKER_BATCH_SIZE"),
        reranker_timeout_s=_int_env("RERANKER_TIMEOUT_S"),
        reranker_stage_timeout_s=_float_env("RERANKER_STAGE_TIMEOUT_S"),
        relevance_score_floor=_float_env("RELEVANCE_SCORE_FLOOR"),
        evidence_quality_enabled=_bool_env("EVIDENCE_QUALITY_ENABLED"),
        max_urls=_int_env("MAX_URLS"),
        crawl_concurrency=_int_env("CRAWL_CONCURRENCY"),
        crawl_timeout_s=_int_env("CRAWL_TIMEOUT_S"),
        default_token_budget=_int_env("DEFAULT_TOKEN_BUDGET"),
        domain_blocklist=_set_env("DOMAIN_BLOCKLIST"),
        domain_allowlist=_set_env("DOMAIN_ALLOWLIST"),
        allowlist_only=_bool_env("ALLOWLIST_ONLY"),
        crawl_respect_robots_txt=_bool_env("CRAWL_RESPECT_ROBOTS_TXT"),
        crawl_per_host_concurrency=_int_env("CRAWL_PER_HOST_CONCURRENCY"),
        crawl_page_timeout_s=_int_env("CRAWL_PAGE_TIMEOUT_S"),
        crawler_user_agent=_required("CRAWLER_USER_AGENT"),
        crawler_robots_user_agent=_required("CRAWLER_ROBOTS_USER_AGENT"),
        searxng_api_key=_configured_optional("SEARXNG_API_KEY"),
        crawl4ai_api_key=_configured_optional("CRAWL4AI_API_KEY"),
        reranker_api_key=_configured_optional("RERANKER_API_KEY"),
        markdown_extractor_favor_recall=_bool_env("MARKDOWN_EXTRACTOR_FAVOR_RECALL"),
        markdown_extractor_include_comments=_bool_env("MARKDOWN_EXTRACTOR_INCLUDE_COMMENTS"),
        markdown_extractor_include_tables=_bool_env("MARKDOWN_EXTRACTOR_INCLUDE_TABLES"),
        max_request_body_bytes=_int_env("MAX_REQUEST_BODY_BYTES"),
        max_response_body_bytes=_int_env("MAX_RESPONSE_BODY_BYTES"),
        search_route_deadline_s=_float_env("SEARCH_ROUTE_DEADLINE_S"),
        fetch_route_deadline_s=_float_env("FETCH_ROUTE_DEADLINE_S"),
        map_route_deadline_s=_float_env("MAP_ROUTE_DEADLINE_S"),
        site_crawl_route_deadline_s=_float_env("SITE_CRAWL_ROUTE_DEADLINE_S"),
        discovery_timeout_s=_float_env("DISCOVERY_TIMEOUT_S"),
        searxng_config_cache_ttl_s=_float_env("SEARXNG_CONFIG_CACHE_TTL_S"),
        discovery_open_sources=_tuple_env("DISCOVERY_OPEN_SOURCES"),
        discovery_engines=_tuple_env("DISCOVERY_ENGINES"),
        discovery_engine_pause_s=_float_env("DISCOVERY_ENGINE_PAUSE_S"),
        discovery_rest_s=_float_tuple_env("DISCOVERY_REST_S"),
        discovery_state_path=_required("DISCOVERY_STATE_PATH"),
        discovery_browser_backup_enabled=_bool_env("DISCOVERY_BROWSER_BACKUP_ENABLED"),
        chunk_timeout_s=_float_env("CHUNK_TIMEOUT_S"),
        max_inflight_searches=_int_env("MAX_INFLIGHT_SEARCHES"),
        max_inflight_fetches=_int_env("MAX_INFLIGHT_FETCHES"),
        max_inflight_maps=_int_env("MAX_INFLIGHT_MAPS"),
        max_inflight_crawls=_int_env("MAX_INFLIGHT_CRAWLS"),
        admission_wait_s=_float_env("ADMISSION_WAIT_S"),
        admission_retry_after_s=_int_env("ADMISSION_RETRY_AFTER_S"),
        max_internal_fanout=_int_env("MAX_INTERNAL_FANOUT"),
        max_content_bytes=_int_env("MAX_CONTENT_BYTES"),
        max_crawl_response_bytes=_int_env("MAX_CRAWL_RESPONSE_BYTES"),
        chunk_concurrency=_int_env("CHUNK_CONCURRENCY"),
        site_default_delay_s=_float_env("SITE_DEFAULT_DELAY_S"),
        site_max_jitter_s=_float_env("SITE_MAX_JITTER_S"),
        site_max_cooldown_s=_int_env("SITE_MAX_COOLDOWN_S"),
        robots_cache_ttl_s=_int_env("ROBOTS_CACHE_TTL_S"),
        max_robots_bytes=_int_env("MAX_ROBOTS_BYTES"),
        max_sitemap_bytes=_int_env("MAX_SITEMAP_BYTES"),
        max_sitemap_entries=_int_env("MAX_SITEMAP_ENTRIES"),
        max_sitemap_documents=_int_env("MAX_SITEMAP_DOCUMENTS"),
        search_profiles=_load_search_profiles(),
        url_safety_policy=_load_url_safety_policy(),
        mcp_allowed_hosts=_required_csv_env("MCP_ALLOWED_HOSTS"),
        mcp_allowed_origins=_required_csv_env("MCP_ALLOWED_ORIGINS"),
    )
