import re
from ipaddress import ip_address
from pathlib import Path
from string import Template

import anyio
import httpx
import pytest
import yaml

from orchestrator.chunking.service import InProcessSemanticChunker
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.pipeline_seams import build_deps_from_settings
from orchestrator.resource_policy import ResourcePolicy
from orchestrator.settings import load_settings
from orchestrator.tests.crawl4ai_stub import BROWSER, StubbedCrawl4ai, crawler
from orchestrator.tests.site_api_samples import (
    ANSWER_API,
    ANSWER_URL,
    QUESTION_API,
    README_API,
    REPOSITORY_URL,
    stubbed_sites,
)
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import FetchIdentity, FetchOptions

COMPOSE_MANIFESTS = (
    "docker-compose.yml",
    "docker-compose.production.yml",
    "thorondor_cli/assets/docker-compose.yml",
)
CRAWL4AI_IMAGE_COPIES = (
    "docker-compose.yml",
    ".env.example",
    ".env.production.example",
    "thorondor_cli/templates/env.example",
    "thorondor_cli/templates/env.production.example",
)
REQUESTED_PAGE = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE)
SITE_CRAWLER = FetchOptions(identity=FetchIdentity.SITE_CRAWLER)

SHIPPED_ENVIRONMENTS = [
    (".env.example",),
    (".env.example", ".env.llamacpp.example"),
    (".env.example", ".env.production.example"),
    ("thorondor_cli/templates/env.example",),
    ("thorondor_cli/templates/env.example", "thorondor_cli/templates/env.llamacpp.example"),
    ("thorondor_cli/templates/env.example", "thorondor_cli/templates/env.production.example"),
]
REQUIRED = [
    "LOG_LEVEL",
    "SEARXNG_URL",
    "CRAWL4AI_URL",
    "CHUNKER_DEFAULT_STRATEGY_VERSION",
    "CHUNKER_MAX_SEGMENTS_DP",
    "REWARD_CACHE_MAX_SIZE",
    "EMBEDDING_ENDPOINT",
    "EMBEDDING_MODEL",
    "EMBEDDING_API_KEY",
    "EMBEDDING_BATCH_SIZE",
    "EMBEDDING_CONCURRENCY",
    "EMBEDDING_TIMEOUT_S",
    "RERANKER_ENDPOINT",
    "RERANKER_MODEL",
    "RERANKER_PATH",
    "RERANKER_BATCH_SIZE",
    "RERANKER_TIMEOUT_S",
    "RERANKER_STAGE_TIMEOUT_S",
    "RELEVANCE_SCORE_FLOOR",
    "EVIDENCE_QUALITY_ENABLED",
    "MAX_URLS",
    "CRAWL_CONCURRENCY",
    "CRAWL_TIMEOUT_S",
    "CRAWL_PAGE_TIMEOUT_S",
    "MAX_CRAWL_RESPONSE_BYTES",
    "DEFAULT_TOKEN_BUDGET",
    "DOMAIN_BLOCKLIST",
    "DOMAIN_ALLOWLIST",
    "ALLOWLIST_ONLY",
    "CRAWL_RESPECT_ROBOTS_TXT",
    "CRAWL_PER_HOST_CONCURRENCY",
    "CRAWLER_USER_AGENT",
    "CRAWLER_ROBOTS_USER_AGENT",
    "SEARXNG_API_KEY",
    "CRAWL4AI_API_KEY",
    "RERANKER_API_KEY",
    "MARKDOWN_EXTRACTOR_FAVOR_RECALL",
    "MARKDOWN_EXTRACTOR_INCLUDE_COMMENTS",
    "MARKDOWN_EXTRACTOR_INCLUDE_TABLES",
    "MAX_REQUEST_BODY_BYTES",
    "MAX_RESPONSE_BODY_BYTES",
    "SEARCH_ROUTE_DEADLINE_S",
    "FETCH_ROUTE_DEADLINE_S",
    "MAP_ROUTE_DEADLINE_S",
    "SITE_CRAWL_ROUTE_DEADLINE_S",
    "DISCOVERY_TIMEOUT_S",
    "SEARXNG_CONFIG_CACHE_TTL_S",
    "DISCOVERY_OPEN_SOURCES",
    "DISCOVERY_ENGINES",
    "DISCOVERY_ENGINE_PAUSE_S",
    "DISCOVERY_REST_S",
    "DISCOVERY_STATE_PATH",
    "DISCOVERY_BROWSER_BACKUP_ENABLED",
    "CHUNK_TIMEOUT_S",
    "MAX_INFLIGHT_SEARCHES",
    "MAX_INFLIGHT_FETCHES",
    "MAX_INFLIGHT_MAPS",
    "MAX_INFLIGHT_CRAWLS",
    "ADMISSION_WAIT_S",
    "ADMISSION_RETRY_AFTER_S",
    "MAX_INTERNAL_FANOUT",
    "MAX_CONTENT_BYTES",
    "CHUNK_CONCURRENCY",
    "SITE_DEFAULT_DELAY_S",
    "SITE_MAX_JITTER_S",
    "SITE_MAX_COOLDOWN_S",
    "ROBOTS_CACHE_TTL_S",
    "MAX_ROBOTS_BYTES",
    "MAX_SITEMAP_BYTES",
    "MAX_SITEMAP_ENTRIES",
    "MAX_SITEMAP_DOCUMENTS",
    "SEARCH_PROFILE_QUICK_TOKEN_BUDGET",
    "SEARCH_PROFILE_QUICK_MAX_URLS",
    "SEARCH_PROFILE_QUICK_MAX_PASSAGES",
    "SEARCH_PROFILE_RESEARCH_TOKEN_BUDGET",
    "SEARCH_PROFILE_RESEARCH_MAX_URLS",
    "SEARCH_PROFILE_RESEARCH_MAX_PASSAGES",
    "SEARCH_PROFILE_DEEP_TOKEN_BUDGET",
    "SEARCH_PROFILE_DEEP_MAX_URLS",
    "SEARCH_PROFILE_DEEP_MAX_PASSAGES",
    "URL_SAFETY_BLOCKED_IP_CATEGORIES",
    "URL_SAFETY_BLOCKED_SPECIAL_IPS",
    "URL_SAFETY_NAT64_NETWORKS",
    "URL_SAFETY_SIX_TO_FOUR_NETWORKS",
    "URL_SAFETY_IPV4_COMPAT_NETWORKS",
    "DNS_LOOKUP_TIMEOUT_S",
    "MCP_ALLOWED_HOSTS",
    "MCP_ALLOWED_ORIGINS",
]


def set_required_env(monkeypatch):
    values = {
        "LOG_LEVEL": "INFO",
        "SEARXNG_URL": "http://searxng:8080",
        "CRAWL4AI_URL": "http://crawl4ai:11235",
        "CHUNKER_DEFAULT_STRATEGY_VERSION": "cluster-semantic@2",
        "CHUNKER_MAX_SEGMENTS_DP": "10000",
        "REWARD_CACHE_MAX_SIZE": "100000",
        "EMBEDDING_ENDPOINT": "http://embedding:80",
        "EMBEDDING_MODEL": "bge-m3",
        "EMBEDDING_API_KEY": "",
        "EMBEDDING_BATCH_SIZE": "64",
        "EMBEDDING_CONCURRENCY": "16",
        "EMBEDDING_TIMEOUT_S": "30",
        "RERANKER_ENDPOINT": "http://reranker:80",
        "RERANKER_MODEL": "rerank",
        "RERANKER_PATH": "/rerank",
        "RERANKER_BATCH_SIZE": "32",
        "RERANKER_TIMEOUT_S": "30",
        "RERANKER_STAGE_TIMEOUT_S": "45",
        "RELEVANCE_SCORE_FLOOR": "0.0",
        "EVIDENCE_QUALITY_ENABLED": "false",
        "MAX_URLS": "6",
        "CRAWL_CONCURRENCY": "12",
        "CRAWL_TIMEOUT_S": "25",
        "CRAWL_PAGE_TIMEOUT_S": "15",
        "MAX_CRAWL_RESPONSE_BYTES": "40000000",
        "DEFAULT_TOKEN_BUDGET": "4000",
        "DOMAIN_BLOCKLIST": "",
        "DOMAIN_ALLOWLIST": "",
        "ALLOWLIST_ONLY": "false",
        "CRAWL_RESPECT_ROBOTS_TXT": "true",
        "CRAWL_PER_HOST_CONCURRENCY": "3",
        "CRAWLER_USER_AGENT": "ThorondorBot/1.0 (+https://example.test/contact)",
        "CRAWLER_ROBOTS_USER_AGENT": "ThorondorBot",
        "SEARXNG_API_KEY": "",
        "CRAWL4AI_API_KEY": "",
        "RERANKER_API_KEY": "",
        "MARKDOWN_EXTRACTOR_FAVOR_RECALL": "true",
        "MARKDOWN_EXTRACTOR_INCLUDE_COMMENTS": "false",
        "MARKDOWN_EXTRACTOR_INCLUDE_TABLES": "true",
        "MAX_REQUEST_BODY_BYTES": "32768",
        "MAX_RESPONSE_BODY_BYTES": "2097152",
        "SEARCH_ROUTE_DEADLINE_S": "120",
        "FETCH_ROUTE_DEADLINE_S": "60",
        "MAP_ROUTE_DEADLINE_S": "90",
        "SITE_CRAWL_ROUTE_DEADLINE_S": "120",
        "DISCOVERY_TIMEOUT_S": "30",
        "SEARXNG_CONFIG_CACHE_TTL_S": "5",
        "DISCOVERY_OPEN_SOURCES": "mwmbl",
        "DISCOVERY_ENGINES": "duckduckgo,yahoo,seznam,bing",
        "DISCOVERY_ENGINE_PAUSE_S": "10",
        "DISCOVERY_REST_S": "3600,21600,86400",
        "DISCOVERY_STATE_PATH": "/var/lib/thorondor/discovery-state.sqlite3",
        "DISCOVERY_BROWSER_BACKUP_ENABLED": "false",
        "CHUNK_TIMEOUT_S": "45",
        "MAX_INFLIGHT_SEARCHES": "4",
        "MAX_INFLIGHT_FETCHES": "8",
        "MAX_INFLIGHT_MAPS": "4",
        "MAX_INFLIGHT_CRAWLS": "2",
        "ADMISSION_WAIT_S": "0.05",
        "ADMISSION_RETRY_AFTER_S": "1",
        "MAX_INTERNAL_FANOUT": "20",
        "MAX_CONTENT_BYTES": "262144",
        "CHUNK_CONCURRENCY": "4",
        "SITE_DEFAULT_DELAY_S": "0.5",
        "SITE_MAX_JITTER_S": "0.25",
        "SITE_MAX_COOLDOWN_S": "300",
        "ROBOTS_CACHE_TTL_S": "86400",
        "MAX_ROBOTS_BYTES": "262144",
        "MAX_SITEMAP_BYTES": "262144",
        "MAX_SITEMAP_ENTRIES": "500",
        "MAX_SITEMAP_DOCUMENTS": "16",
        "SEARCH_PROFILE_QUICK_TOKEN_BUDGET": "2000",
        "SEARCH_PROFILE_QUICK_MAX_URLS": "5",
        "SEARCH_PROFILE_QUICK_MAX_PASSAGES": "5",
        "SEARCH_PROFILE_RESEARCH_TOKEN_BUDGET": "8000",
        "SEARCH_PROFILE_RESEARCH_MAX_URLS": "12",
        "SEARCH_PROFILE_RESEARCH_MAX_PASSAGES": "20",
        "SEARCH_PROFILE_DEEP_TOKEN_BUDGET": "16000",
        "SEARCH_PROFILE_DEEP_MAX_URLS": "20",
        "SEARCH_PROFILE_DEEP_MAX_PASSAGES": "40",
        "URL_SAFETY_BLOCKED_IP_CATEGORIES": "loopback,link_local,private,reserved,multicast,unspecified",
        "URL_SAFETY_BLOCKED_SPECIAL_IPS": "169.254.169.254,fd00:ec2::254",
        "URL_SAFETY_NAT64_NETWORKS": "64:ff9b::/96",
        "URL_SAFETY_SIX_TO_FOUR_NETWORKS": "2002::/16",
        "URL_SAFETY_IPV4_COMPAT_NETWORKS": "::/96",
        "DNS_LOOKUP_TIMEOUT_S": "5",
        "MCP_ALLOWED_HOSTS": "127.0.0.1:*,localhost:*,[::1]:*,thorondor:*,orchestrator:*",
        "MCP_ALLOWED_ORIGINS": (
            "http://127.0.0.1:*,http://localhost:*,http://[::1]:*,"
            "http://thorondor:*,http://orchestrator:*"
        ),
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize("name", REQUIRED)
def test_missing_required_var_raises(monkeypatch, name):
    set_required_env(monkeypatch)
    monkeypatch.delenv(name, raising=False)

    with pytest.raises(RuntimeError, match=name):
        load_settings()


def test_domain_blocklist_parses_explicit_configuration(monkeypatch):
    set_required_env(monkeypatch)
    monkeypatch.setenv("DOMAIN_BLOCKLIST", "a.com, b.com")
    monkeypatch.setenv("DOMAIN_ALLOWLIST", "safe.com")
    monkeypatch.setenv("ALLOWLIST_ONLY", "true")
    monkeypatch.setenv("CRAWL_RESPECT_ROBOTS_TXT", "false")
    monkeypatch.setenv("CRAWL_PER_HOST_CONCURRENCY", "2")
    monkeypatch.setenv("RERANKER_API_KEY", "secret")
    monkeypatch.setenv("RERANKER_BATCH_SIZE", "7")
    monkeypatch.setenv("RERANKER_TIMEOUT_S", "45")
    monkeypatch.setenv("RERANKER_STAGE_TIMEOUT_S", "60")
    monkeypatch.setenv("RELEVANCE_SCORE_FLOOR", "0.25")

    settings = load_settings()

    assert settings.domain_blocklist == {"a.com", "b.com"}
    assert settings.domain_allowlist == {"safe.com"}
    assert settings.allowlist_only is True
    assert settings.crawl_respect_robots_txt is False
    assert settings.crawl_per_host_concurrency == 2
    assert settings.crawler_user_agent == "ThorondorBot/1.0 (+https://example.test/contact)"
    assert settings.crawler_robots_user_agent == "ThorondorBot"
    assert settings.reranker_api_key == "secret"
    assert settings.max_urls == 6
    assert settings.crawl_concurrency == 12
    assert settings.crawl_timeout_s == 25
    assert settings.crawl_page_timeout_s == 15
    assert settings.max_crawl_response_bytes == 40_000_000
    assert settings.default_token_budget == 4000
    assert settings.reranker_path == "/rerank"
    assert settings.reranker_batch_size == 7
    assert settings.reranker_timeout_s == 45
    assert settings.reranker_stage_timeout_s == 60.0
    assert settings.relevance_score_floor == 0.25
    assert settings.evidence_quality_enabled is False
    assert settings.log_level == "INFO"
    assert settings.markdown_extractor_favor_recall is True
    assert settings.markdown_extractor_include_comments is False
    assert settings.markdown_extractor_include_tables is True
    assert settings.max_request_body_bytes == 32768
    assert settings.max_response_body_bytes == 2097152
    assert settings.search_route_deadline_s == 120
    assert settings.fetch_route_deadline_s == 60
    assert settings.map_route_deadline_s == 90
    assert settings.site_crawl_route_deadline_s == 120
    assert settings.discovery_timeout_s == 30
    assert settings.searxng_config_cache_ttl_s == 5.0
    assert settings.discovery_open_sources == ("mwmbl",)
    assert settings.discovery_engines == ("duckduckgo", "yahoo", "seznam", "bing")
    assert settings.discovery_engine_pause_s == 10
    assert settings.discovery_rest_s == (3600, 21600, 86400)
    assert settings.discovery_state_path == "/var/lib/thorondor/discovery-state.sqlite3"
    assert settings.discovery_browser_backup_enabled is False
    assert settings.chunk_timeout_s == 45
    assert settings.max_inflight_searches == 4
    assert settings.max_inflight_fetches == 8
    assert settings.max_inflight_maps == 4
    assert settings.max_inflight_crawls == 2
    assert settings.admission_wait_s == 0.05
    assert settings.admission_retry_after_s == 1
    assert settings.max_internal_fanout == 20
    assert settings.max_content_bytes == 262144
    assert settings.chunk_concurrency == 4
    assert settings.site_default_delay_s == 0.5
    assert settings.site_max_jitter_s == 0.25
    assert settings.site_max_cooldown_s == 300
    assert settings.robots_cache_ttl_s == 86400
    assert settings.max_robots_bytes == 262144
    assert settings.max_sitemap_bytes == 262144
    assert settings.max_sitemap_entries == 500
    assert settings.max_sitemap_documents == 16
    assert settings.search_profiles["quick"].token_budget == 2000
    assert settings.search_profiles["research"].max_urls == 12
    assert settings.search_profiles["deep"].max_passages == 40
    assert settings.url_safety_policy.blocked_ip_categories == {
        "loopback",
        "link_local",
        "private",
        "reserved",
        "multicast",
        "unspecified",
    }
    assert settings.url_safety_policy.dns_lookup_timeout_s == 5.0


each_shipped_environment = pytest.mark.parametrize("paths", SHIPPED_ENVIRONMENTS, ids="+".join)


def load_shipped_settings(monkeypatch, paths):
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                monkeypatch.setenv(*line.split("=", 1))
    return load_settings()


@each_shipped_environment
def test_shipped_search_route_deadline_covers_every_stage(monkeypatch, paths):
    settings = load_shipped_settings(monkeypatch, paths)

    assert settings.search_route_deadline_s == 150
    assert settings.reranker_stage_timeout_s == 45.0
    assert settings.reranker_stage_timeout_s == ResourcePolicy().rerank_stage_deadline_s
    assert settings.search_route_deadline_s >= (
        settings.discovery_timeout_s
        + settings.crawl_timeout_s
        + settings.chunk_timeout_s
        + settings.reranker_stage_timeout_s
    )


@each_shipped_environment
def test_shipped_discovery_settings_are_the_designed_ones(monkeypatch, paths):
    settings = load_shipped_settings(monkeypatch, paths)

    assert settings.discovery_timeout_s == 30
    assert settings.searxng_config_cache_ttl_s == 5.0
    assert settings.discovery_open_sources == ("mwmbl",)
    assert settings.discovery_engines == ("duckduckgo", "yahoo", "seznam")
    assert settings.discovery_engine_pause_s == 10
    assert settings.discovery_rest_s == (3600, 21600, 86400)
    assert settings.discovery_state_path == "/var/lib/thorondor/discovery-state.sqlite3"
    assert settings.discovery_browser_backup_enabled is True
    assert settings.url_safety_policy.dns_lookup_timeout_s == 5.0


def test_source_lists_keep_their_order_and_may_hold_spaces(monkeypatch):
    set_required_env(monkeypatch)
    monkeypatch.setenv("DISCOVERY_ENGINES", " yahoo , bing,duckduckgo ")
    monkeypatch.setenv("DISCOVERY_OPEN_SOURCES", "")

    settings = load_settings()

    assert settings.discovery_engines == ("yahoo", "bing", "duckduckgo")
    assert settings.discovery_open_sources == ()


@each_shipped_environment
def test_shipped_admission_wait_gives_a_request_time_for_its_turn(monkeypatch, paths):
    assert load_shipped_settings(monkeypatch, paths).admission_wait_s == 30


@each_shipped_environment
@pytest.mark.parametrize(
    "name",
    [
        "search_route_deadline_s",
        "fetch_route_deadline_s",
        "map_route_deadline_s",
        "site_crawl_route_deadline_s",
        "admission_wait_s",
    ],
)
def test_shipped_environment_keeps_the_time_limits_that_the_relay_assumes(
    monkeypatch, paths, name
):
    settings = load_shipped_settings(monkeypatch, paths)

    assert getattr(settings, name) == getattr(ResourcePolicy(), name)


@pytest.mark.parametrize(
    "name",
    [
        "MAX_URLS",
        "RERANKER_PATH",
        "RERANKER_STAGE_TIMEOUT_S",
        "ALLOWLIST_ONLY",
        "MCP_ALLOWED_HOSTS",
        "MCP_ALLOWED_ORIGINS",
        "CHUNKER_DEFAULT_STRATEGY_VERSION",
        "EMBEDDING_ENDPOINT",
        "EMBEDDING_MODEL",
        "EMBEDDING_TIMEOUT_S",
        "DNS_LOOKUP_TIMEOUT_S",
        "SEARXNG_CONFIG_CACHE_TTL_S",
    ],
)
def test_blank_required_var_raises(monkeypatch, name):
    set_required_env(monkeypatch)
    monkeypatch.setenv(name, "  ")

    with pytest.raises(RuntimeError, match=name):
        load_settings()


def test_mcp_allowlists_preserve_case_and_patterns_and_wire_into_deps(monkeypatch):
    set_required_env(monkeypatch)
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", " LocalHost:* , 127.0.0.1:8080 , [::1]:* ")
    monkeypatch.setenv(
        "MCP_ALLOWED_ORIGINS",
        " http://LocalHost:* , https://App.Example:8443 ",
    )

    settings = load_settings()
    deps = build_deps_from_settings(settings)

    try:
        assert settings.mcp_allowed_hosts == ("LocalHost:*", "127.0.0.1:8080", "[::1]:*")
        assert settings.mcp_allowed_origins == (
            "http://LocalHost:*",
            "https://App.Example:8443",
        )
        assert deps.mcp_allowed_hosts == settings.mcp_allowed_hosts
        assert deps.mcp_allowed_origins == settings.mcp_allowed_origins
    finally:
        anyio.run(deps.aclose)


@pytest.mark.parametrize("name", ["MCP_ALLOWED_HOSTS", "MCP_ALLOWED_ORIGINS"])
@pytest.mark.parametrize("value", [",", " , ", "localhost:*, ,127.0.0.1:*", "localhost:*,"])
def test_mcp_allowlists_reject_blank_csv_entries(monkeypatch, name, value):
    set_required_env(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=name):
        load_settings()


def test_optional_vars_must_exist_but_can_be_blank(monkeypatch):
    set_required_env(monkeypatch)

    settings = load_settings()

    assert settings.domain_blocklist == set()
    assert settings.searxng_api_key is None
    assert settings.crawl4ai_api_key is None
    assert settings.embedding_api_key is None
    assert settings.reranker_api_key is None


def test_invalid_crawl_concurrency_rejected(monkeypatch):
    set_required_env(monkeypatch)
    monkeypatch.setenv("CRAWL_CONCURRENCY", "999")

    with pytest.raises(RuntimeError):
        load_settings()


@pytest.mark.parametrize("value", ["0", "-1", "16001"])
def test_default_token_budget_out_of_bounds_is_rejected(monkeypatch, value):
    set_required_env(monkeypatch)
    monkeypatch.setenv("DEFAULT_TOKEN_BUDGET", value)

    with pytest.raises(RuntimeError, match="DEFAULT_TOKEN_BUDGET must be between 1 and 16000"):
        load_settings()


@pytest.mark.parametrize("value", ["1", "16000"])
def test_default_token_budget_boundaries_are_accepted(monkeypatch, value):
    set_required_env(monkeypatch)
    monkeypatch.setenv("DEFAULT_TOKEN_BUDGET", value)

    assert load_settings().default_token_budget == int(value)


@pytest.mark.parametrize(
    "path",
    [
        "docker-compose.yml",
        "docker-compose.production.yml",
        "thorondor_cli/assets/docker-compose.yml",
    ],
)
def test_compose_manifests_forward_evidence_quality_setting(path):
    manifest = Path(path).read_text(encoding="utf-8")

    assert 'EVIDENCE_QUALITY_ENABLED: "${EVIDENCE_QUALITY_ENABLED}"' in manifest


@pytest.mark.parametrize(
    "path",
    [
        "docker-compose.yml",
        "docker-compose.production.yml",
        "thorondor_cli/assets/docker-compose.yml",
    ],
)
def test_compose_manifests_forward_resource_policy(path):
    manifest = Path(path).read_text(encoding="utf-8")

    for name in (
        "CRAWL_PAGE_TIMEOUT_S",
        "MAX_CRAWL_RESPONSE_BYTES",
        "MAX_REQUEST_BODY_BYTES",
        "MAX_RESPONSE_BODY_BYTES",
        "SEARCH_ROUTE_DEADLINE_S",
        "FETCH_ROUTE_DEADLINE_S",
        "MAP_ROUTE_DEADLINE_S",
        "SITE_CRAWL_ROUTE_DEADLINE_S",
        "DISCOVERY_TIMEOUT_S",
        "SEARXNG_CONFIG_CACHE_TTL_S",
        "DISCOVERY_OPEN_SOURCES",
        "DISCOVERY_ENGINES",
        "DISCOVERY_ENGINE_PAUSE_S",
        "DISCOVERY_REST_S",
        "DISCOVERY_STATE_PATH",
        "DISCOVERY_BROWSER_BACKUP_ENABLED",
        "CHUNK_TIMEOUT_S",
        "RERANKER_STAGE_TIMEOUT_S",
        "MAX_INFLIGHT_SEARCHES",
        "MAX_INFLIGHT_FETCHES",
        "MAX_INFLIGHT_MAPS",
        "MAX_INFLIGHT_CRAWLS",
        "ADMISSION_WAIT_S",
        "ADMISSION_RETRY_AFTER_S",
        "MAX_INTERNAL_FANOUT",
        "MAX_CONTENT_BYTES",
        "CHUNK_CONCURRENCY",
        "SITE_DEFAULT_DELAY_S",
        "SITE_MAX_JITTER_S",
        "SITE_MAX_COOLDOWN_S",
        "ROBOTS_CACHE_TTL_S",
        "MAX_ROBOTS_BYTES",
        "MAX_SITEMAP_BYTES",
        "MAX_SITEMAP_ENTRIES",
        "MAX_SITEMAP_DOCUMENTS",
        "DNS_LOOKUP_TIMEOUT_S",
        "MCP_ALLOWED_HOSTS",
        "MCP_ALLOWED_ORIGINS",
    ):
        assert f'{name}: "${{{name}}}"' in manifest


@pytest.mark.parametrize("path", COMPOSE_MANIFESTS)
def test_compose_manifests_use_thorondor_state_volume(path):
    manifest = Path(path).read_text(encoding="utf-8")

    assert "thorondor-state:/var/lib/thorondor" in manifest
    assert "thorondor-page-cache" not in manifest


@pytest.mark.parametrize("path", COMPOSE_MANIFESTS)
def test_compose_manifests_inline_chunker_settings_and_limit_orchestrator_memory(path):
    manifest = Path(path).read_text(encoding="utf-8")
    compose = yaml.safe_load(manifest)
    services = compose["services"]

    assert "chunker" not in services
    assert "thorondor-chunker" not in services

    service_name = "thorondor" if "thorondor" in services else "orchestrator"
    service = services[service_name]
    assert service["mem_limit"] == "${ORCHESTRATOR_MEM_LIMIT:?}"
    assert _template_values().get("ORCHESTRATOR_MEM_LIMIT") == "1536m"

    environment = service["environment"]
    assert "CHUNKER_URL" not in environment
    assert "CHUNKER_API_KEY" not in environment
    for name in (
        "CHUNKER_DEFAULT_STRATEGY_VERSION",
        "CHUNKER_MAX_SEGMENTS_DP",
        "REWARD_CACHE_MAX_SIZE",
        "EMBEDDING_ENDPOINT",
        "EMBEDDING_MODEL",
        "EMBEDDING_BATCH_SIZE",
        "EMBEDDING_CONCURRENCY",
        "EMBEDDING_TIMEOUT_S",
    ):
        assert environment[name] == f"${{{name}}}"
    assert environment["EMBEDDING_API_KEY"] == "${EMBEDDING_API_KEY?}"


@pytest.mark.parametrize(
    ("compose_file", "service", "env_files", "expected_concurrency"),
    [
        ("docker-compose.yml", "orchestrator", [".env.example"], 16),
        ("docker-compose.yml", "orchestrator", [".env.example", ".env.llamacpp.example"], 1),
        (
            "docker-compose.production.yml",
            "thorondor",
            [".env.example", ".env.production.example"],
            16,
        ),
        (
            "thorondor_cli/assets/docker-compose.yml",
            "orchestrator",
            ["thorondor_cli/templates/env.example"],
            16,
        ),
        (
            "thorondor_cli/assets/docker-compose.yml",
            "orchestrator",
            ["thorondor_cli/templates/env.example", "thorondor_cli/templates/env.llamacpp.example"],
            1,
        ),
    ],
    ids=["base", "llamacpp", "production", "packaged", "packaged-llamacpp"],
)
def test_shipped_stack_starts_orchestrator_with_embedding_limits_and_v2_strategy(
    monkeypatch, compose_file, service, env_files, expected_concurrency
):
    lines = [
        line
        for name in env_files
        for line in Path(name).read_text(encoding="utf-8").splitlines()
    ]
    values = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))
    compose = yaml.safe_load(Path(compose_file).read_text(encoding="utf-8"))
    environment = compose["services"][service]["environment"]
    rendered = {
        name: Template(value.replace("?}", "}")).substitute(values)
        for name, value in environment.items()
    }
    for name, value in rendered.items():
        monkeypatch.setenv(name, value)

    settings = load_settings()

    assert settings.chunker_default_strategy_version == "cluster-semantic@2"
    assert settings.embedding_concurrency == expected_concurrency
    assert settings.embedding_timeout_s == 30.0
    assert settings.embedding_timeout_s < settings.chunk_timeout_s


@pytest.mark.parametrize(
    ("name", "value", "match"),
    [
        ("CRAWL_PAGE_TIMEOUT_S", "0", "(?i)crawl_page_timeout_s"),
        ("CRAWL_TIMEOUT_S", "1", "CRAWL_TIMEOUT_S"),
        ("CHUNKER_DEFAULT_STRATEGY_VERSION", "cluster-semantic@1", "CHUNKER_DEFAULT_STRATEGY_VERSION"),
        ("CHUNKER_DEFAULT_STRATEGY_VERSION", "unknown@9", "CHUNKER_DEFAULT_STRATEGY_VERSION"),
        ("CHUNKER_MAX_SEGMENTS_DP", "0", "CHUNKER_MAX_SEGMENTS_DP"),
        ("REWARD_CACHE_MAX_SIZE", "0", "REWARD_CACHE_MAX_SIZE"),
        ("EMBEDDING_BATCH_SIZE", "0", "EMBEDDING_BATCH_SIZE"),
        ("EMBEDDING_CONCURRENCY", "0", "EMBEDDING_CONCURRENCY"),
        ("EMBEDDING_TIMEOUT_S", "0", "EMBEDDING_TIMEOUT_S"),
        ("EMBEDDING_TIMEOUT_S", "-1", "EMBEDDING_TIMEOUT_S"),
        ("RERANKER_STAGE_TIMEOUT_S", "0", "RERANKER_STAGE_TIMEOUT_S"),
        ("RERANKER_STAGE_TIMEOUT_S", "-1", "RERANKER_STAGE_TIMEOUT_S"),
        ("RERANKER_STAGE_TIMEOUT_S", "29", "RERANKER_STAGE_TIMEOUT_S must be >= RERANKER_TIMEOUT_S"),
        ("MAX_CRAWL_RESPONSE_BYTES", "0", "(?i)max_crawl_response_bytes"),
        ("MAX_REQUEST_BODY_BYTES", "0", "max_request_body_bytes"),
        ("SEARCH_ROUTE_DEADLINE_S", "0", "search_route_deadline_s"),
        ("ADMISSION_WAIT_S", "-1", "admission_wait_s"),
        ("DISCOVERY_ENGINE_PAUSE_S", "-1", "(?i)discovery_engine_pause_s"),
        ("SEARXNG_CONFIG_CACHE_TTL_S", "-0.1", "SEARXNG_CONFIG_CACHE_TTL_S"),
        ("DNS_LOOKUP_TIMEOUT_S", "0", "DNS_LOOKUP_TIMEOUT_S"),
        ("DNS_LOOKUP_TIMEOUT_S", "-1", "DNS_LOOKUP_TIMEOUT_S"),
        ("DISCOVERY_REST_S", "", "DISCOVERY_REST_S"),
        ("DISCOVERY_REST_S", "3600,soon,86400", "(?i)discovery_rest_s"),
        ("DISCOVERY_REST_S", "3600,0,86400", "(?i)discovery_rest_s"),
        ("DISCOVERY_BROWSER_BACKUP_ENABLED", "maybe", "DISCOVERY_BROWSER_BACKUP_ENABLED"),
        ("MAX_CONTENT_BYTES", "3000000", "max_content_bytes"),
        ("MAX_INTERNAL_FANOUT", "5", "MAX_INTERNAL_FANOUT"),
        ("SITE_DEFAULT_DELAY_S", "-1", "SITE_DEFAULT_DELAY_S"),
        ("SITE_MAX_JITTER_S", "-1", "SITE_MAX_JITTER_S"),
        ("SITE_MAX_COOLDOWN_S", "0", "SITE_MAX_COOLDOWN_S"),
        ("ROBOTS_CACHE_TTL_S", "86401", "ROBOTS_CACHE_TTL_S"),
        ("MAX_ROBOTS_BYTES", "262145", "MAX_ROBOTS_BYTES"),
        ("MAX_SITEMAP_BYTES", "262145", "MAX_SITEMAP_BYTES"),
        ("MAX_SITEMAP_ENTRIES", "501", "MAX_SITEMAP_ENTRIES"),
        ("MAX_SITEMAP_DOCUMENTS", "21", "MAX_SITEMAP_DOCUMENTS"),
        ("MAX_URLS", "21", "MAX_URLS must be between 1 and 20"),
        (
            "SEARCH_PROFILE_DEEP_MAX_URLS",
            "21",
            "search profile max_urls must be <= 20",
        ),
    ],
)
def test_invalid_resource_policy_rejected(monkeypatch, name, value, match):
    set_required_env(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=match):
        load_settings()


@pytest.mark.parametrize(
    "name",
    [
        "EMBEDDING_TIMEOUT_S",
        "RERANKER_STAGE_TIMEOUT_S",
        "RELEVANCE_SCORE_FLOOR",
        "SEARCH_ROUTE_DEADLINE_S",
        "FETCH_ROUTE_DEADLINE_S",
        "MAP_ROUTE_DEADLINE_S",
        "SITE_CRAWL_ROUTE_DEADLINE_S",
        "DISCOVERY_TIMEOUT_S",
        "SEARXNG_CONFIG_CACHE_TTL_S",
        "DNS_LOOKUP_TIMEOUT_S",
        "DISCOVERY_ENGINE_PAUSE_S",
        "DISCOVERY_REST_S",
        "CHUNK_TIMEOUT_S",
        "ADMISSION_WAIT_S",
        "SITE_DEFAULT_DELAY_S",
        "SITE_MAX_JITTER_S",
    ],
)
@pytest.mark.parametrize("value", ["NaN", "inf", "-inf"])
def test_non_finite_float_settings_are_rejected(monkeypatch, name, value):
    set_required_env(monkeypatch)
    monkeypatch.setenv(
        name,
        f"3600,{value},86400" if name == "DISCOVERY_REST_S" else value,
    )

    with pytest.raises(RuntimeError, match=name):
        load_settings()


def test_build_deps_wires_reranker_stage_timeout_and_in_process_chunker(monkeypatch):
    set_required_env(monkeypatch)
    monkeypatch.setenv("RERANKER_TIMEOUT_S", "20")
    monkeypatch.setenv("RERANKER_STAGE_TIMEOUT_S", "55.5")
    monkeypatch.setenv("CRAWL_CONCURRENCY", "7")
    monkeypatch.setenv("SEARXNG_CONFIG_CACHE_TTL_S", "0")
    monkeypatch.setenv("DNS_LOOKUP_TIMEOUT_S", "2.5")

    settings = load_settings()
    deps = build_deps_from_settings(settings)

    try:
        assert deps.resource_policy.rerank_stage_deadline_s == 55.5
        assert deps.resource_policy.crawl_concurrency == 7
        assert deps.discovery.config_cache_ttl_s == 0.0
        assert settings.url_safety_policy.dns_lookup_timeout_s == 2.5
        assert deps.reranker.timeout_s == 20
        assert deps.reranker.stage_timeout_s == 55.5
        assert deps.reranker.enforces_stage_deadline is True
        assert isinstance(deps.chunker, InProcessSemanticChunker)
    finally:
        anyio.run(deps.aclose)


@pytest.mark.parametrize(
    ("name", "value", "match"),
    [
        ("CRAWLER_USER_AGENT", "ThorondorBot/1.0", "contact URL"),
        ("CRAWLER_USER_AGENT", "ThorondorBot/1.0\r\nX: y (+https://example.test/contact)", "newline"),
        ("CRAWLER_ROBOTS_USER_AGENT", "*", "robots user-agent token"),
        ("CRAWLER_ROBOTS_USER_AGENT", "AnotherBot", "must appear"),
    ],
)
def test_invalid_crawler_identity_rejected(monkeypatch, name, value, match):
    set_required_env(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=match):
        load_settings()


def _template_values() -> dict[str, str]:
    lines = Path(".env.example").read_text(encoding="utf-8").splitlines()
    return dict(
        line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")
    )


def test_environment_template_loads_with_the_page_reading_defaults(monkeypatch):
    template = _template_values()
    assert len(template) == 99
    for retired in (
        "THORONDOR_EGRESS_PROXY_IMAGE",
        "THORONDOR_TEI_IMAGE",
        "EMBEDDING_MODEL_REVISION",
        "RERANKER_MODEL_REVISION",
        "PROXY_HOST",
        "PROXY_PORT",
    ):
        assert retired not in template
    assert template["EMBEDDING_ENDPOINT"] == "http://embedding:8080"
    assert template["EMBEDDING_MODEL"] == "bge-m3"
    assert template["RERANKER_ENDPOINT"] == "http://reranker:8080"
    assert template["RERANKER_MODEL"] == "bge-reranker-v2-m3"
    assert template["RERANKER_PATH"] == "/reranking"

    for name, value in template.items():
        monkeypatch.setenv(name, value)

    settings = load_settings()

    assert settings.crawl_page_timeout_s == 15
    assert settings.max_crawl_response_bytes == 40_000_000
    assert settings.crawl_concurrency == 12
    assert settings.crawl_per_host_concurrency == 3
    assert settings.crawl_timeout_s == 25


@pytest.mark.parametrize("path", COMPOSE_MANIFESTS)
def test_compose_manifests_retire_egress_proxy_and_bundled_models(path):
    compose = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    services = compose["services"]

    assert "egress-proxy" not in services
    assert "thorondor-egress-proxy" not in services
    assert "embedding" not in services
    assert "reranker" not in services


@pytest.mark.parametrize(
    "path",
    [
        "docker-compose.llamacpp.yml",
        "thorondor_cli/assets/docker-compose.llamacpp.yml",
    ],
)
def test_llamacpp_overlay_declares_self_contained_model_services(path):
    services = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["services"]

    for name in ("embedding", "reranker"):
        assert services[name]["profiles"] == ["llamacpp-models"]
        assert services[name]["restart"] == "unless-stopped"
        assert services[name]["networks"] == ["internal"]


def _service_definition(manifest: str, service: str) -> str:
    start = manifest.index(f"\n  {service}:\n") + 1
    following = re.search(r"\n {0,2}[a-z]", manifest[start:])
    return manifest[start:] if following is None else manifest[start : start + following.start()]


@pytest.mark.parametrize("path", COMPOSE_MANIFESTS)
def test_compose_manifests_limit_the_memory_of_crawl4ai(path):
    definition = _service_definition(Path(path).read_text(encoding="utf-8"), "crawl4ai")

    assert 'mem_limit: "${CRAWL4AI_MEM_LIMIT}"' in definition
    assert _template_values().get("CRAWL4AI_MEM_LIMIT") == "3g"


def test_every_copy_of_the_crawl4ai_image_names_the_same_digest():
    digests = {
        path: re.findall(
            r"unclecode/crawl4ai@(sha256:[0-9a-f]{64})",
            Path(path).read_text(encoding="utf-8"),
        )
        for path in CRAWL4AI_IMAGE_COPIES
    }

    assert all(len(found) == 1 for found in digests.values()), digests
    assert len({found[0] for found in digests.values()}) == 1, digests


def _page_reader_from_environment(monkeypatch, crawl4ai: StubbedCrawl4ai, **values: str):
    set_required_env(monkeypatch)
    for name, value in values.items():
        monkeypatch.setenv(name, value)

    class StubbedAsyncClient(httpx.AsyncClient):
        def __init__(self, *_args, **_kwargs):
            super().__init__(transport=httpx.MockTransport(crawl4ai))

    monkeypatch.setattr(httpx, "AsyncClient", StubbedAsyncClient)
    return build_deps_from_settings(load_settings()).extractor


def test_page_timeout_setting_reaches_the_request(monkeypatch):
    url = "https://a.test/page"
    crawl4ai = StubbedCrawl4ai()
    reader = _page_reader_from_environment(
        monkeypatch, crawl4ai, CRAWL_PAGE_TIMEOUT_S="7"
    )

    run_in_virtual_time(reader.fetch, [url], frozenset({"markdown"}), False, REQUESTED_PAGE)

    assert crawl4ai.page_timeouts == {url: 7000}


@pytest.mark.parametrize("respects_robots", ("true", "false"))
def test_robots_setting_reaches_only_the_requests_of_the_site_crawler(
    monkeypatch, respects_robots
):
    asked_for, crawled = "https://a.test/page", "https://b.test/page"
    user_agent = "ThorondorBot/9.4 (+https://operator.test/contact)"
    crawl4ai = StubbedCrawl4ai()
    reader = _page_reader_from_environment(
        monkeypatch,
        crawl4ai,
        CRAWL_RESPECT_ROBOTS_TXT=respects_robots,
        CRAWLER_USER_AGENT=user_agent,
    )

    for url, options in ((asked_for, REQUESTED_PAGE), (crawled, SITE_CRAWLER)):
        run_in_virtual_time(reader.fetch, [url], frozenset({"markdown"}), False, options)

    assert crawl4ai.urls_by_identity() == {
        BROWSER: [asked_for],
        crawler(respects_robots == "true", user_agent): [crawled],
    }


def _addresses_read_with_permission_for_a_site_api(
    monkeypatch, url: str, address_of_every_host: str, **values: str
) -> list[str]:
    crawl4ai = stubbed_sites()
    reader = _page_reader_from_environment(monkeypatch, crawl4ai, **values)
    monkeypatch.setattr(
        "orchestrator.url_safety.resolve_host_ips",
        lambda _host: [ip_address(address_of_every_host)],
    )
    options = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE, allow_site_api=True)

    outcomes = anyio.run(reader.fetch, [url], frozenset({"markdown"}), False, options)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    return crawl4ai.addresses


@pytest.mark.parametrize(
    ("url", "values", "expected"),
    [
        (ANSWER_URL, {}, [ANSWER_API, QUESTION_API]),
        (ANSWER_URL, {"DOMAIN_BLOCKLIST": "api.stackexchange.com"}, [ANSWER_URL]),
        (ANSWER_URL, {"DOMAIN_BLOCKLIST": "stackexchange.com"}, [ANSWER_URL]),
        (ANSWER_URL, {"DOMAIN_BLOCKLIST": "api.github.com"}, [ANSWER_API, QUESTION_API]),
        (
            ANSWER_URL,
            {"ALLOWLIST_ONLY": "true", "DOMAIN_ALLOWLIST": "stackoverflow.com"},
            [ANSWER_URL],
        ),
        (
            ANSWER_URL,
            {"ALLOWLIST_ONLY": "true", "DOMAIN_ALLOWLIST": "stackoverflow.com,stackexchange.com"},
            [ANSWER_API, QUESTION_API],
        ),
        (REPOSITORY_URL, {}, [README_API]),
        (REPOSITORY_URL, {"DOMAIN_BLOCKLIST": "api.github.com"}, [REPOSITORY_URL]),
        (
            REPOSITORY_URL,
            {"ALLOWLIST_ONLY": "true", "DOMAIN_ALLOWLIST": "github.com"},
            [README_API],
        ),
    ],
)
def test_domain_lists_of_the_operator_decide_whether_a_site_api_is_read(
    monkeypatch, url, values, expected
):
    addresses = _addresses_read_with_permission_for_a_site_api(
        monkeypatch, url, "93.184.216.34", **values
    )

    assert addresses == expected


@pytest.mark.parametrize("url", (ANSWER_URL, REPOSITORY_URL))
def test_site_api_at_a_private_address_is_not_read(monkeypatch, url):
    addresses = _addresses_read_with_permission_for_a_site_api(monkeypatch, url, "10.0.0.7")

    assert addresses == [url]


def test_answer_limit_setting_ends_a_page_as_too_large(monkeypatch):
    reader = _page_reader_from_environment(
        monkeypatch, StubbedCrawl4ai(), MAX_CRAWL_RESPONSE_BYTES="64"
    )

    outcomes, _ended_at = run_in_virtual_time(
        reader.fetch, ["https://a.test/page"], frozenset({"markdown"}), False, REQUESTED_PAGE
    )

    assert outcomes[0].code == FetchOutcomeCode.CONTENT_TOO_LARGE


def test_response_limit_of_thorondor_does_not_limit_an_answer_of_crawl4ai(monkeypatch):
    reader = _page_reader_from_environment(
        monkeypatch,
        StubbedCrawl4ai(),
        MAX_RESPONSE_BODY_BYTES="256",
        MAX_CONTENT_BYTES="128",
        MAX_ROBOTS_BYTES="128",
        MAX_SITEMAP_BYTES="128",
    )

    outcomes, _ended_at = run_in_virtual_time(
        reader.fetch, ["https://a.test/page"], frozenset({"markdown"}), False, REQUESTED_PAGE
    )

    assert outcomes[0].code == FetchOutcomeCode.CONTENT


def test_admission_wait_setting_does_not_limit_the_wait_for_a_page_slot(monkeypatch):
    first, second = "https://a.test/page", "https://b.test/page"
    crawl4ai = StubbedCrawl4ai(seconds={first: 5})
    reader = _page_reader_from_environment(
        monkeypatch, crawl4ai, CRAWL_CONCURRENCY="1", ADMISSION_WAIT_S="0"
    )

    outcomes, _ended_at = run_in_virtual_time(
        reader.fetch, [first, second], frozenset({"markdown"}), False, REQUESTED_PAGE
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
