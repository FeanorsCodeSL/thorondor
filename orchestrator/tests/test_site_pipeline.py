from dataclasses import replace

import anyio
import pytest

from orchestrator import fakes
from orchestrator.models import CrawlRequest, MapRequest
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.site_pipeline import run_crawl, run_map
from orchestrator.tests.crawl4ai_stub import (
    StubbedCrawl4ai,
    empty_text_file_answer,
    page_answer,
    short_file_answer,
    stubbed_extractor,
)
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import (
    DiscoveryEngineFailure,
    DiscoveryOutcome,
    DiscoveryResult,
    FetchStageOutcome,
    Page,
)


def _content(
    url,
    *,
    final_url=None,
    body="body",
    html=None,
    links=None,
    status=200,
    content_type="text/html",
):
    final = final_url or url
    page = Page(
        url=url,
        title=final,
        markdown=body,
        html=body if html is None else html,
        requested_url=url,
        final_url=final,
        status_code=status,
        content_type=content_type,
        links=links or {},
    )
    return FetchStageOutcome(
        requested_url=url,
        final_url=final,
        code=FetchOutcomeCode.CONTENT,
        retrieval_method="fixture_browser",
        elapsed_ms=1,
        status_code=status,
        content_type=content_type,
        title=final,
        links=links or {},
        link_targets=tuple(
            item["href"] for group in (links or {}).values() for item in group
        ),
        page=page,
    )


def _failure(url, status=404):
    return FetchStageOutcome(
        requested_url=url,
        final_url=url,
        code=FetchOutcomeCode.UPSTREAM_FAILURE,
        retrieval_method="fixture_browser",
        elapsed_ms=1,
        status_code=status,
    )


class SiteExtractor:
    supported_capabilities = frozenset(
        {"markdown", "javascript", "links", "metadata", "raw_html", "pdf", "document"}
    )

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    async def fetch(self, urls, capabilities, include_raw_html, options):
        self.calls.append((list(urls), frozenset(capabilities), include_raw_html))
        return [self.outcomes.get(url, _failure(url)) for url in urls]


def _site_deps(overrides=None):
    seed = "https://example.com/docs/start"
    robots = "https://example.com/robots.txt"
    sitemap = "https://example.com/sitemap.xml"
    sitemap_index = "https://example.com/sitemap_index.xml"
    outcomes = {
        seed: _content(
            seed,
            body="# Start",
            links={
                "internal": [
                    {"href": "/docs/linked"},
                    {"href": "/private/hidden"},
                ]
            },
        ),
        robots: _content(
            robots,
            body="User-agent: ThorondorBot\nDisallow: /private\nSitemap: /sitemap.xml",
        ),
        sitemap: _content(
            sitemap,
            body="""<urlset>
<url><loc>https://example.com/docs/sitemap-page</loc><lastmod>2026-08-04</lastmod></url>
<url><loc>https://example.com/private/hidden</loc></url>
</urlset>""",
        ),
        sitemap_index: _failure(sitemap_index),
        "https://example.com/docs/linked": _content(
            "https://example.com/docs/linked",
            body="# Linked",
        ),
        "https://example.com/docs/sitemap-page": _content(
            "https://example.com/docs/sitemap-page",
            body="# Sitemap page",
        ),
    }
    outcomes.update(overrides or {})
    extractor = SiteExtractor(outcomes)
    deps = fakes.deps(extractor=extractor)
    deps.crawl_url_safety = lambda url: "unsafe" not in url
    return deps, extractor


def test_map_fuses_sitemap_and_bfs_with_robots_and_terminal_states():
    deps, extractor = _site_deps()

    response = anyio.run(
        run_map,
        MapRequest(
            url="https://example.com/docs/start",
            max_pages=3,
            max_depth=2,
        ),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert response.schema_version == "thorondor.map.v1"
    assert response.outcome == "completed"
    assert response.effective_url == "https://example.com/docs/start"
    assert records["https://example.com/docs/start"].states[-1] == "fetched"
    assert records["https://example.com/docs/sitemap-page"].sources == ["sitemap"]
    assert records["https://example.com/docs/sitemap-page"].modified_at == "2026-08-04"
    assert records["https://example.com/docs/linked"].sources == ["link"]
    assert records["https://example.com/private/hidden"].reason in {
        "outside_seed_path",
        "robots_refused",
    }
    assert response.stats.sitemap_documents == 1
    assert response.stats.pages_succeeded == 3
    assert response.stats.robots_source == "network"
    assert all("unsafe" not in call[0][0] for call in extractor.calls)


def test_site_pipeline_parses_browser_wrapped_robots_and_sitemap_documents():
    seed = "https://example.com/docs/start"
    robots = "https://example.com/robots.txt"
    sitemap = "https://example.com/sitemap.xml"
    outcomes = {
        seed: _content(seed, body="# Start"),
        robots: _content(
            robots,
            body="```\nUser-agent: *\nDisallow: /docs/private\nSitemap: /sitemap.xml\n```",
            html=(
                '<html><body><pre style="white-space: pre-wrap;">'
                "User-agent: *\nDisallow: /docs/private\nSitemap: /sitemap.xml"
                "</pre></body></html>"
            ),
            content_type="text/plain",
        ),
        sitemap: _content(
            sitemap,
            body="https://example.com/docs/from-sitemap",
            html=(
                '<html><body><div id="webkit-xml-viewer-source-xml">'
                "<urlset><url><loc>https://example.com/docs/from-sitemap</loc></url>"
                "<url><loc>https://example.com/docs/private/hidden</loc></url></urlset>"
                "</div></body></html>"
            ),
            content_type="application/xml",
        ),
        "https://example.com/sitemap_index.xml": _failure(
            "https://example.com/sitemap_index.xml"
        ),
        "https://example.com/docs/from-sitemap": _content(
            "https://example.com/docs/from-sitemap"
        ),
    }
    deps = fakes.deps(extractor=SiteExtractor(outcomes))

    response = anyio.run(
        run_map,
        MapRequest(url=seed, sitemap="only", max_pages=2),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert "https://example.com/docs/from-sitemap" in records
    assert records["https://example.com/docs/private/hidden"].reason == "robots_refused"
    assert response.stats.sitemap_documents == 1


def test_sitemap_only_does_not_admit_page_links():
    deps, _extractor = _site_deps()

    response = anyio.run(
        run_map,
        MapRequest(
            url="https://example.com/docs/start",
            sitemap="only",
            max_pages=3,
        ),
        deps,
    )

    assert "https://example.com/docs/linked" not in {record.url for record in response.urls}
    assert "https://example.com/docs/sitemap-page" in {
        record.url for record in response.urls
    }


def test_site_operation_reports_when_robots_snapshot_comes_from_cache():
    deps, extractor = _site_deps()
    request = MapRequest(
        url="https://example.com/docs/start",
        sitemap="skip",
        max_pages=1,
    )

    first = anyio.run(run_map, request, deps)
    second = anyio.run(run_map, request, deps)

    robots_url = "https://example.com/robots.txt"
    assert first.stats.robots_source == "network"
    assert second.stats.robots_source == "cache"
    assert [call[0][0] for call in extractor.calls].count(robots_url) == 1


def test_crawl_returns_typed_page_results_and_shared_map_diagnostics():
    deps, _extractor = _site_deps()

    response = anyio.run(
        run_crawl,
        CrawlRequest(
            url="https://example.com/docs/start",
            max_pages=2,
            capabilities=["markdown", "links", "metadata"],
        ),
        deps,
    )

    assert response.schema_version == "thorondor.crawl.v1"
    assert len(response.results) == 2
    assert all(result.outcome == "content" for result in response.results)
    assert all(result.markdown for result in response.results)
    assert response.stats.pages_succeeded == 2
    assert response.outcome == "limit_reached"


@pytest.mark.parametrize(
    ("run", "request_type"),
    ((run_map, MapRequest), (run_crawl, CrawlRequest)),
    ids=("map", "crawl"),
)
def test_slow_sitemaps_leave_time_for_the_pages(run, request_type):
    seed = "https://example.com/docs/start"
    index = "https://example.com/sitemap.xml"
    parts = [f"https://example.com/sitemap-{number}.xml" for number in range(30)]
    names = "".join(f"<sitemap><loc>{part}</loc></sitemap>" for part in parts)
    page = "https://example.com/docs/from-sitemap-0"
    outcomes = {
        index: _content(index, body=f"<sitemapindex>{names}</sitemapindex>"),
        page: _content(page),
    }
    for number, part in enumerate(parts):
        address = f"https://example.com/docs/from-sitemap-{number}"
        outcomes[part] = _content(part, body=f"<urlset><url><loc>{address}</loc></url></urlset>")

    class SlowSitemaps(SiteExtractor):
        async def fetch(self, urls, capabilities, include_raw_html, options):
            await anyio.sleep(7 if "sitemap-" in urls[0] and urls[0].endswith(".xml") else 1)
            return await super().fetch(urls, capabilities, include_raw_html, options)

    deps, extractor = _site_deps(outcomes)
    deps.extractor = SlowSitemaps(extractor.outcomes)
    deps.max_sitemap_documents = 30

    response, _elapsed = run_in_virtual_time(run, request_type(url=seed, max_pages=3), deps)

    records = {record.url: record for record in response.urls}
    assert records[page].states[-1] == "fetched"
    assert "sitemap_time_limit_reached" in response.warnings


def test_failed_page_attempts_consume_the_page_limit():
    first = "https://example.com/docs/first"
    second = "https://example.com/docs/second"
    seed = "https://example.com/docs/start"
    deps, extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": first}, {"href": second}]},
            ),
            first: _failure(first, status=503),
            second: _content(second, body="# Second"),
        }
    )

    response = anyio.run(
        run_map,
        MapRequest(url=seed, sitemap="skip", max_pages=2),
        deps,
    )

    records = {record.url: record for record in response.urls}
    calls = [call[0][0] for call in extractor.calls]
    assert response.outcome == "limit_reached"
    assert records[first].states[-1] == "failed"
    assert records[second].states[-1] == "cancelled"
    assert second not in calls


def test_site_page_limit_is_clamped_to_internal_fanout():
    deps, extractor = _site_deps()
    deps.resource_policy = replace(
        deps.resource_policy,
        max_internal_fanout=1,
    )

    response = anyio.run(
        run_map,
        MapRequest(
            url="https://example.com/docs/start",
            sitemap="skip",
            max_pages=3,
        ),
        deps,
    )

    assert response.outcome == "limit_reached"
    assert "max_pages_clamped_to_internal_fanout" in response.warnings
    assert "https://example.com/docs/linked" not in [
        call[0][0] for call in extractor.calls
    ]


def test_seed_redirect_rehomes_scope_and_robots_origin():
    requested = "https://www.example.com/old/start"
    effective = "https://docs.example.com/guide/start"
    outcomes = {
        requested: _content(requested, final_url=effective, body="# Effective"),
        "https://docs.example.com/robots.txt": _content(
            "https://docs.example.com/robots.txt",
            body="User-agent: *\nAllow: /",
        ),
        "https://docs.example.com/sitemap.xml": _failure(
            "https://docs.example.com/sitemap.xml"
        ),
        "https://docs.example.com/sitemap_index.xml": _failure(
            "https://docs.example.com/sitemap_index.xml"
        ),
    }
    extractor = SiteExtractor(outcomes)
    deps = fakes.deps(extractor=extractor)
    deps.crawl_url_safety = lambda _url: True

    response = anyio.run(
        run_map,
        MapRequest(url=requested, sitemap="skip", max_pages=1),
        deps,
    )

    assert response.requested_origin == "https://www.example.com"
    assert response.effective_origin == "https://docs.example.com"
    assert response.effective_url == effective
    assert [call[0][0] for call in extractor.calls] == [
        requested,
        "https://docs.example.com/robots.txt",
    ]


def test_unsafe_seed_fails_without_target_dispatch():
    deps, extractor = _site_deps()
    deps.crawl_url_safety = lambda _url: False

    response = anyio.run(
        run_map,
        MapRequest(url="http://127.0.0.1/admin"),
        deps,
    )

    assert response.outcome == "unsafe_seed"
    assert extractor.calls == []


def test_unsafe_seed_redirect_has_matching_terminal_reason():
    requested = "https://example.com/docs/start"
    final = "http://127.0.0.1/admin"
    deps, _extractor = _site_deps(
        {requested: _content(requested, final_url=final)}
    )
    deps.crawl_url_safety = lambda url: url != final

    response = anyio.run(
        run_map,
        MapRequest(url=requested, sitemap="skip", max_pages=1),
        deps,
    )

    assert response.outcome == "unsafe_redirect"
    assert response.urls[0].states[-1] == "failed"
    assert response.urls[0].reason == "unsafe_redirect"
    assert {
        item.outcome: item.count for item in response.stats.fetch_outcomes
    } == {"unsafe_redirect": 1}


def test_optional_search_augmentation_has_independent_source_diagnostic():
    class SiteDiscovery(fakes.FakeDiscovery):
        async def search(self, query, _sources, freshness=None):
            assert query == "site:example.com"
            assert freshness is None
            return DiscoveryOutcome(
                [
                    DiscoveryResult(
                        "Search page",
                        "https://example.com/docs/search-page",
                        "",
                        "fixture",
                        1,
                    )
                ],
                [],
            )

    search_url = "https://example.com/docs/search-page"
    deps, _extractor = _site_deps({search_url: _content(search_url, body="# Search")})
    deps.discovery = SiteDiscovery()

    response = anyio.run(
        run_map,
        MapRequest(
            url="https://example.com/docs/start",
            sitemap="skip",
            include_search=True,
            max_pages=2,
        ),
        deps,
    )

    record = next(item for item in response.urls if item.url == search_url)
    assert record.sources == ["search"]
    assert {item.source: item.count for item in response.stats.source_counts}["search"] == 1


def test_optional_search_augmentation_reports_degraded_discovery():
    class DegradedSiteDiscovery(fakes.FakeDiscovery):
        async def search(self, _query, _sources, freshness=None):
            assert freshness is None
            return DiscoveryOutcome(
                [],
                [DiscoveryEngineFailure("fixture", "upstream_status_error")],
            )

    deps, _extractor = _site_deps()
    deps.discovery = DegradedSiteDiscovery()

    response = anyio.run(
        run_map,
        MapRequest(
            url="https://example.com/docs/start",
            sitemap="skip",
            include_search=True,
            max_pages=1,
        ),
        deps,
    )

    assert "search_augmentation_degraded" in response.warnings


def test_crawl_stats_reflect_local_processing_failure():
    class BrokenCleaner:
        def clean(self, _page):
            raise TypeError("broken cleaner")

    seed = "https://example.com/docs/start"
    deps, _extractor = _site_deps({seed: _content(seed, body="# Start")})
    deps.markdown_cleaner = BrokenCleaner()

    response = anyio.run(
        run_crawl,
        CrawlRequest(
            url="https://example.com/docs/start",
            sitemap="skip",
            max_pages=1,
            capabilities=["markdown", "links", "metadata"],
        ),
        deps,
    )

    assert response.outcome == "partial"
    assert response.results[0].outcome == "local_processing_failure"
    assert response.stats.pages_succeeded == 0
    assert response.stats.pages_failed == 1
    assert {
        item.outcome: item.count for item in response.stats.fetch_outcomes
    } == {"local_processing_failure": 1}


def test_non_seed_redirect_outside_scope_is_not_returned_or_traversed():
    source = "https://example.com/docs/linked"
    final = "https://outside.example/landing"
    deps, extractor = _site_deps(
        {
            source: _content(
                source,
                final_url=final,
                body="# Outside",
                links={"internal": [{"href": "https://outside.example/next"}]},
            )
        }
    )

    response = anyio.run(
        run_crawl,
        CrawlRequest(
            url="https://example.com/docs/start",
            sitemap="skip",
            max_pages=3,
            capabilities=["markdown", "links", "metadata"],
        ),
        deps,
    )

    record = next(item for item in response.urls if item.url == source)
    assert record.states[-1] == "failed"
    assert record.reason == "outside_origin"
    assert all(result.final_url != final for result in response.results)
    assert "https://outside.example/robots.txt" not in [
        call[0][0] for call in extractor.calls
    ]
    assert "https://outside.example/next" not in {
        item.url for item in response.urls
    }


def test_sitemap_indexes_are_cycle_safe_and_preserve_partial_outcomes():
    seed = "https://example.com/docs/start"
    index = "https://example.com/index.xml"
    nested = "https://example.com/nested.xml"
    redirected_sitemap = "https://outside.example/sitemap.xml"
    outcomes = {
        seed: _content(seed, body="# Start"),
        "https://example.com/robots.txt": _content(
            "https://example.com/robots.txt",
            body=(
                "User-agent: ThorondorBot\n"
                "Disallow: /private\n"
                "Sitemap: /index.xml"
            ),
        ),
        index: _content(
            index,
            body=(
                "<sitemapindex>"
                f"<sitemap><loc>{index}</loc></sitemap>"
                f"<sitemap><loc>{nested}</loc></sitemap>"
                "</sitemapindex>"
            ),
        ),
        nested: _content(
            nested,
            body="""<urlset>
<url><loc>https://example.com/docs/good</loc></url>
<url><loc>https://example.com/docs/fail</loc></url>
<url><loc>https://example.com/private/hidden</loc></url>
<url><loc>https://example.com/docs/unsafe</loc></url>
</urlset>""",
        ),
        "https://example.com/sitemap.xml": _content(
            "https://example.com/sitemap.xml",
            final_url=redirected_sitemap,
            body="<urlset/>",
        ),
        "https://example.com/sitemap_index.xml": _failure(
            "https://example.com/sitemap_index.xml"
        ),
        "https://example.com/docs/good": _content(
            "https://example.com/docs/good",
            body="# Good",
        ),
        "https://example.com/docs/fail": _failure(
            "https://example.com/docs/fail",
            status=503,
        ),
    }
    extractor = SiteExtractor(outcomes)
    deps = fakes.deps(extractor=extractor)
    deps.crawl_url_safety = lambda url: "unsafe" not in url

    response = anyio.run(
        run_map,
        MapRequest(url=seed, sitemap="only", max_pages=4),
        deps,
    )

    records = {record.url: record for record in response.urls}
    calls = [call[0][0] for call in extractor.calls]
    assert response.outcome == "partial"
    assert response.stats.sitemap_documents_attempted == 4
    assert response.stats.sitemap_documents == 2
    assert calls.count(index) == 1
    assert calls.count(nested) == 1
    assert records["https://example.com/docs/good"].states[-1] == "fetched"
    assert records["https://example.com/docs/fail"].states[-1] == "failed"
    assert records["https://example.com/private/hidden"].reason in {
        "outside_seed_path",
        "robots_refused",
    }
    assert records["https://example.com/docs/unsafe"].reason == "unsafe_target"
    assert "sitemap_redirect_outside_scope" in response.warnings
    assert "https://outside.example/robots.txt" not in calls


def test_failed_sitemap_fetches_consume_the_document_limit():
    seed = "https://example.com/docs/start"
    declared = "https://example.com/declared.xml"
    outcomes = {
        seed: _content(seed, body="# Start"),
        "https://example.com/robots.txt": _content(
            "https://example.com/robots.txt",
            body=f"User-agent: *\nAllow: /\nSitemap: {declared}",
        ),
        declared: _failure(declared, status=503),
        "https://example.com/sitemap.xml": _failure(
            "https://example.com/sitemap.xml",
            status=503,
        ),
        "https://example.com/sitemap_index.xml": _failure(
            "https://example.com/sitemap_index.xml",
            status=503,
        ),
    }
    extractor = SiteExtractor(outcomes)
    deps = fakes.deps(extractor=extractor)
    deps.max_sitemap_documents = 2

    response = anyio.run(
        run_map,
        MapRequest(url=seed, sitemap="only", max_pages=1),
        deps,
    )

    calls = [call[0][0] for call in extractor.calls]
    assert response.stats.sitemap_documents_attempted == 2
    assert response.stats.sitemap_documents == 0
    assert declared in calls
    assert "https://example.com/sitemap.xml" in calls
    assert "https://example.com/sitemap_index.xml" not in calls
    assert "sitemap_document_limit_reached" in response.warnings
    assert "sitemap_upstream_failure" in response.warnings


def test_sitemap_candidate_checks_are_bounded_before_network_dispatch():
    seed = "https://example.com/docs/start"
    sitemap_index = "https://example.com/sitemap.xml"
    nested = [f"https://sub-{index}.example.com/sitemap.xml" for index in range(6)]
    outcomes = {
        seed: _content(seed, body="# Start"),
        "https://example.com/robots.txt": _content(
            "https://example.com/robots.txt",
            body="User-agent: *\nAllow: /",
        ),
        sitemap_index: _content(
            sitemap_index,
            body=(
                "<sitemapindex>"
                + "".join(f"<sitemap><loc>{url}</loc></sitemap>" for url in nested)
                + "</sitemapindex>"
            ),
        ),
        "https://example.com/sitemap_index.xml": _failure(
            "https://example.com/sitemap_index.xml"
        ),
    }
    extractor = SiteExtractor(outcomes)
    deps = fakes.deps(extractor=extractor)
    deps.resource_policy = replace(deps.resource_policy, max_internal_fanout=3)

    response = anyio.run(
        run_map,
        MapRequest(
            url=seed,
            sitemap="only",
            max_pages=1,
            include_subdomains=True,
        ),
        deps,
    )

    assert "sitemap_candidate_limit_reached" in response.warnings
    assert len(
        {
            url.split("/", 3)[2]
            for call in extractor.calls
            for url in call[0]
            if "sub-" in url
        }
    ) <= 1


def test_robots_fetches_are_bounded_by_internal_fanout():
    seed = "https://example.com/docs/start"
    subdomain = "https://sub.example.com/docs/page"
    deps, extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": subdomain}]},
            )
        }
    )
    deps.resource_policy = replace(deps.resource_policy, max_internal_fanout=1)

    response = anyio.run(
        run_map,
        MapRequest(
            url=seed,
            sitemap="skip",
            max_pages=2,
            include_subdomains=True,
        ),
        deps,
    )

    calls = [call[0][0] for call in extractor.calls]
    record = next(item for item in response.urls if item.url == subdomain)
    assert "https://sub.example.com/robots.txt" not in calls
    assert record.reason == "robots_refused"
    assert response.stats.robots_documents_attempted == 1
    assert "robots_document_limit_reached" in response.warnings


def test_non_http_links_do_not_consume_the_discovery_budget_or_reach_the_response():
    seed = "https://example.com/docs/start"
    retained = "https://example.com/docs/retained"
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={
                    "internal": [
                        {"href": "mailto:test@example.com"},
                        {"href": "javascript:alert(1)"},
                        {"href": retained},
                    ]
                },
            )
        }
    )

    response = anyio.run(
        run_map,
        MapRequest(
            url=seed,
            sitemap="skip",
            max_pages=1,
            max_discovered_urls=2,
        ),
        deps,
    )

    assert retained in {record.url for record in response.urls}
    assert all(record.url.startswith("https://") for record in response.urls)
    assert response.stats.non_http_urls_skipped == 2


def test_discovery_limit_stops_safety_work_for_new_candidates():
    seed = "https://example.com/docs/start"
    links = [f"https://example.com/docs/{value}" for value in ("one", "two", "three")]
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": link} for link in links]},
            )
        }
    )
    safety_calls = []

    def safety(url):
        safety_calls.append(url)
        return True

    deps.crawl_url_safety = safety

    response = anyio.run(
        run_map,
        MapRequest(
            url=seed,
            sitemap="skip",
            max_pages=1,
            max_discovered_urls=2,
        ),
        deps,
    )

    assert response.stats.omitted == 2
    assert links[0] in safety_calls
    assert links[1] not in safety_calls
    assert links[2] not in safety_calls


@pytest.mark.parametrize(
    "listed",
    ("http://example.com/docs/listed-{}", "https://example.com/blog/{}", "https://other.test/{}"),
    ids=("other scheme", "other directory", "other site"),
)
def test_addresses_out_of_scope_do_not_take_the_place_of_pages(listed):
    seed = "https://example.com/docs/start"
    first, second = "https://example.com/docs/first", "https://example.com/docs/second"
    entries = "".join(f"<url><loc>{listed.format(number)}</loc></url>" for number in range(40))

    def links(inside, name):
        outside = [{"href": f"https://elsewhere.test/{name}/{number}"} for number in range(40)]
        return {"internal": [{"href": inside}], "external": outside}

    deps, _extractor = _site_deps(
        {
            seed: _content(seed, body="# Start", links=links(first, "a")),
            first: _content(first, body="# First", links=links(second, "b")),
            second: _content(second, body="# Second"),
            "https://example.com/sitemap.xml": _content(
                "https://example.com/sitemap.xml", body=f"<urlset>{entries}</urlset>"
            ),
        }
    )

    response = anyio.run(
        run_map, MapRequest(url=seed, max_pages=5, max_depth=3, max_discovered_urls=10), deps
    )

    assert [record.url for record in response.urls[:3]] == [seed, first, second]
    assert [record.states[-1] for record in response.urls] == ["fetched"] * 3 + ["filtered"] * 7
    assert response.stats.discovery_limit_omitted == 113
    assert response.outcome == "limit_reached"


def test_site_response_envelopes_omit_items_deterministically():
    seed = "https://example.com/docs/start"
    links = [f"/docs/{index}-" + "x" * 4000 for index in range(12)]
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="y" * 40000,
                links={"internal": [{"href": link} for link in links]},
            )
        }
    )
    deps.resource_policy = replace(
        deps.resource_policy,
        max_response_body_bytes=65536,
        max_content_bytes=65536,
    )

    mapped = anyio.run(
        run_map,
        MapRequest(
            url=seed,
            sitemap="skip",
            max_pages=1,
            max_discovered_urls=20,
        ),
        deps,
    )
    crawled = anyio.run(
        run_crawl,
        CrawlRequest(
            url=seed,
            sitemap="skip",
            max_pages=1,
            capabilities=["markdown", "links", "metadata"],
        ),
        deps,
    )

    assert mapped.stats.omitted > 0
    assert mapped.stats.discovery_limit_omitted == 0
    assert mapped.stats.response_budget_omitted == mapped.stats.omitted
    assert "url_response_budget_reached" in mapped.warnings
    assert crawled.stats.results_omitted == 1
    assert crawled.results == []
    assert "result_response_budget_reached" in crawled.warnings
    assert len(mapped.model_dump_json().encode("utf-8")) <= 65536
    assert len(crawled.model_dump_json().encode("utf-8")) <= 65536


@pytest.mark.parametrize(
    ("capabilities", "body_bytes"),
    [(["markdown"], 1001), (["markdown", "raw_html"], 501)],
    ids=("text", "text-and-raw-html"),
)
def test_crawl_returns_every_page_except_the_oversized_one(capabilities, body_bytes):
    seed = "https://example.com/docs/start"
    large = "https://example.com/docs/large"
    small = "https://example.com/docs/small"
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": large}, {"href": small}]},
            ),
            large: _content(large, body="x" * body_bytes),
            small: _content(small, body="# Small"),
        }
    )
    deps.resource_policy = replace(deps.resource_policy, max_content_bytes=1000)

    response = anyio.run(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=3, capabilities=capabilities),
        deps,
    )
    results = response.results
    failures = [(record.url, record.reason) for record in response.urls if record.reason]

    returned = [result for result in results if result.markdown or result.raw_html]
    reported = [(result.final_url, result.outcome) for result in results] + failures
    assert [result.final_url for result in returned] == [seed, small]
    assert all(result.outcome == "content" for result in returned)
    assert response.outcome == "partial"
    assert response.stats.pages_succeeded == 2
    assert response.stats.pages_failed == 1
    assert {item.outcome: item.count for item in response.stats.fetch_outcomes} == {
        "content": 2,
        "content_too_large": 1,
    }
    assert (large, "content_too_large") in reported


def _padded_sitemap(urls: list[str], padding: int) -> str:
    entries = "".join(f"<url><loc>{url}</loc></url>" for url in urls)
    return f"<urlset><!--{'x' * padding}-->{entries}</urlset>"


def _site_answers(sitemap_padding: int) -> StubbedCrawl4ai:
    seed = "https://example.com/docs/start"
    robots = "https://example.com/robots.txt"
    sitemap = "https://example.com/sitemap.xml"
    rules = "User-agent: *\nDisallow: /private\n" + "# note\n" * 15_000
    document = _padded_sitemap(["https://example.com/docs/listed"], sitemap_padding)
    return StubbedCrawl4ai(
        {
            seed: page_answer(seed, "x" * 300_000),
            robots: page_answer(robots, rules, html=rules, content_type="text/plain"),
            sitemap: page_answer(
                sitemap, document, html=document, content_type="application/xml"
            ),
        }
    )


def test_map_reads_pages_robots_and_sitemaps_over_the_content_limit():
    deps = fakes.deps(extractor=stubbed_extractor(_site_answers(sitemap_padding=150_000)))

    response = anyio.run(
        run_map,
        MapRequest(url="https://example.com/docs/start", max_pages=1),
        deps,
    )

    assert response.stats.robots_state == "available"
    assert response.stats.sitemap_documents == 1
    assert "https://example.com/docs/listed" in {record.url for record in response.urls}


def test_sitemap_over_its_own_limit_is_refused_for_that_limit():
    deps = fakes.deps(extractor=stubbed_extractor(_site_answers(sitemap_padding=300_000)))

    response = anyio.run(
        run_map,
        MapRequest(url="https://example.com/docs/start", max_pages=1),
        deps,
    )

    assert response.stats.sitemap_documents == 0
    assert "sitemap_body_too_large" in response.warnings


def test_crawl_of_a_page_closed_to_robots_ends_as_robots_refused():
    url = "https://example.com/deny"
    deps = fakes.deps(
        extractor=stubbed_extractor(StubbedCrawl4ai(closed_to_robots={url}))
    )

    response = anyio.run(run_crawl, CrawlRequest(url=url), deps)

    assert response.outcome == "robots_refused"
    assert response.results == []


ROBOTS_URL = "https://example.com/robots.txt"


def _crawl_with_robots(answer: dict, **extractor_options):
    seed = "https://example.com/docs/start"
    extractor = stubbed_extractor(
        StubbedCrawl4ai({ROBOTS_URL: answer, seed: page_answer(seed, "Start page.")}),
        **extractor_options,
    )
    return anyio.run(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=1),
        fakes.deps(extractor=extractor),
    )


@pytest.mark.parametrize(
    ("rules", "outcome", "pages"),
    [
        ("User-agent: *\nDisallow: /", "robots_refused", 0),
        ("User-agent: *\nDisallow: /docs/", "robots_refused", 0),
        ("User-agent: *\nDisallow: /deny\n", "completed", 1),
        ("User-agent: *\nDisallow:", "completed", 1),
    ],
    ids=("whole-site", "seed-folder", "other-folder", "nothing"),
)
def test_crawl_follows_a_robots_file_that_crawl4ai_marks_as_failed(rules, outcome, pages):
    response = _crawl_with_robots(short_file_answer(ROBOTS_URL, rules))

    assert response.outcome == outcome
    assert response.stats.robots_state == "available"
    assert len(response.results) == pages


@pytest.mark.parametrize(
    ("answer", "extractor_options"),
    [
        (
            page_answer(
                ROBOTS_URL,
                "User-agent: *\nAllow: /\n" + "# note\n" * 1000,
                content_type="text/plain",
            ),
            {"max_crawl_response_bytes": 5000},
        ),
        (page_answer(ROBOTS_URL, "Complete the CAPTCHA to continue."), {}),
        (short_file_answer(ROBOTS_URL, "Loading", content_type="text/html"), {}),
    ],
    ids=("content_too_large", "challenge", "upstream_failure"),
)
def test_crawl_treats_an_unread_robots_file_as_a_closed_site(answer, extractor_options):
    response = _crawl_with_robots(answer, **extractor_options)

    assert response.outcome == "robots_refused"
    assert response.stats.robots_state == "unreachable"
    assert response.results == []
    assert "robots_unreachable:https://example.com" in response.warnings


def test_crawl_reads_a_site_whose_robots_file_is_empty():
    response = _crawl_with_robots(empty_text_file_answer(ROBOTS_URL))

    assert response.outcome == "completed"
    assert response.stats.robots_state == "available"


def test_crawl_reads_a_site_whose_missing_robots_file_has_no_text():
    response = _crawl_with_robots(
        short_file_answer(ROBOTS_URL, "", content_type="text/html", status=404)
    )

    assert response.outcome == "completed"
    assert response.stats.robots_state == "unavailable"


def test_oversized_first_page_ends_a_crawl_like_one_that_cannot_be_read():
    seed = "https://example.com/docs/start"
    deps, extractor = _site_deps({seed: _content(seed, body="x" * 1001)})
    deps.resource_policy = replace(deps.resource_policy, max_content_bytes=1000)

    response = anyio.run(run_crawl, CrawlRequest(url=seed, max_pages=3), deps)
    failures = [(record.url, record.reason) for record in response.urls if record.reason]

    assert response.outcome == "upstream_failure"
    assert response.results == []
    assert failures == [(seed, "content_too_large")]
    assert response.stats.pages_failed == 1
    assert [urls for urls, _capabilities, _raw_html in extractor.calls] == [[seed]]


def test_oversized_page_behind_a_redirect_leaves_its_target_to_its_own_request():
    seed = "https://example.com/docs/start"
    alias = "https://example.com/docs/alias"
    large = "https://example.com/docs/large"
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": alias}, {"href": large}]},
            ),
            alias: _content(alias, final_url=large, body="x" * 1001),
            large: _content(large, body="x" * 1001),
        }
    )
    deps.resource_policy = replace(deps.resource_policy, max_content_bytes=1000)

    response = anyio.run(
        run_crawl, CrawlRequest(url=seed, sitemap="skip", max_pages=3), deps
    )

    assert {record.url: (record.states[-1], record.reason) for record in response.urls} == {
        seed: ("fetched", None),
        alias: ("failed", "content_too_large"),
        large: ("failed", "content_too_large"),
    }


def test_site_crawl_runs_page_fetches_concurrently_within_crawl_concurrency_and_max_pages():
    import asyncio

    seed = "https://example.com/docs/start"
    pages = [f"https://example.com/docs/page-{index}" for index in range(6)]
    outcomes = {
        seed: _content(
            seed,
            body="# Start",
            links={"internal": [{"href": url} for url in pages]},
        ),
        **{url: _content(url, body=f"# Page {index}") for index, url in enumerate(pages)},
    }
    active = 0
    peak = 0
    fetched_urls = []

    class ConcurrentSiteExtractor(SiteExtractor):
        async def fetch(self, urls, capabilities, include_raw_html, options):
            nonlocal active, peak
            url = urls[0]
            if url in pages:
                fetched_urls.append(url)
                active += 1
                peak = max(peak, active)
                try:
                    await asyncio.sleep(2)
                    return await super().fetch(urls, capabilities, include_raw_html, options)
                finally:
                    active -= 1
            return await super().fetch(urls, capabilities, include_raw_html, options)

    deps, base = _site_deps(outcomes)
    deps.extractor = ConcurrentSiteExtractor(base.outcomes)
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=3)

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=5, max_depth=1),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert peak == 3
    assert len(fetched_urls) == 4
    assert response.outcome == "limit_reached"
    assert [result.final_url for result in response.results] == [seed, *pages[:4]]
    assert records[pages[4]].states[-1] == "cancelled"
    assert records[pages[4]].reason == "page_limit_reached"
    assert records[pages[5]].states[-1] == "cancelled"
    assert records[pages[5]].reason == "page_limit_reached"


def test_concurrent_crawl_commits_results_and_links_deterministically_under_reverse_completion():
    import asyncio

    seed = "https://example.com/docs/start"
    first = "https://example.com/docs/p1"
    second = "https://example.com/docs/p2"
    third = "https://example.com/docs/p3"
    child_one = "https://example.com/docs/child-1"
    child_two = "https://example.com/docs/child-2"
    child_three = "https://example.com/docs/child-3"
    delays = {first: 3.0, second: 2.0, third: 1.0}
    outcomes = {
        seed: _content(
            seed,
            body="# Start",
            links={"internal": [{"href": first}, {"href": second}, {"href": third}]},
        ),
        first: _content(first, body="# First", links={"internal": [{"href": child_one}]}),
        second: _content(second, body="# Second", links={"internal": [{"href": child_two}]}),
        third: _content(third, body="# Third", links={"internal": [{"href": child_three}]}),
        child_one: _content(child_one, body="# Child 1"),
        child_two: _content(child_two, body="# Child 2"),
        child_three: _content(child_three, body="# Child 3"),
    }

    class ReverseOrderExtractor(SiteExtractor):
        async def fetch(self, urls, capabilities, include_raw_html, options):
            delay = delays.get(urls[0], 0.0)
            if delay:
                await asyncio.sleep(delay)
            return await super().fetch(urls, capabilities, include_raw_html, options)

    deps, base = _site_deps(outcomes)
    deps.extractor = ReverseOrderExtractor(base.outcomes)
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=3)

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=5, max_depth=2),
        deps,
    )

    assert [result.final_url for result in response.results] == [
        seed,
        first,
        second,
        third,
        child_one,
    ]
    assert [record.url for record in response.urls] == [
        seed,
        first,
        second,
        third,
        child_one,
        child_two,
        child_three,
    ]
    records = {record.url: record for record in response.urls}
    assert records[child_one].states[-1] == "fetched"
    assert records[child_two].states[-1] == "cancelled"
    assert records[child_two].reason == "page_limit_reached"
    assert records[child_three].states[-1] == "cancelled"
    assert records[child_three].reason == "page_limit_reached"


@pytest.mark.parametrize(
    ("alias_delay", "target_delay"),
    [(1.0, 3.0), (3.0, 1.0)],
    ids=("alias-finishes-first", "target-finishes-first"),
)
def test_concurrent_duplicate_final_url_redirect_emits_one_result_without_clobbering_target(
    alias_delay,
    target_delay,
):
    import asyncio

    seed = "https://example.com/docs/start"
    alias = "https://example.com/docs/alias"
    target = "https://example.com/docs/target"
    delays = {alias: alias_delay, target: target_delay}
    outcomes = {
        seed: _content(
            seed,
            body="# Start",
            links={"internal": [{"href": alias}, {"href": target}]},
        ),
        alias: _content(alias, final_url=target, body="# Target via alias"),
        target: _content(target, body="# Target direct"),
    }

    class DelayedExtractor(SiteExtractor):
        async def fetch(self, urls, capabilities, include_raw_html, options):
            delay = delays.get(urls[0], 0.0)
            if delay:
                await asyncio.sleep(delay)
            return await super().fetch(urls, capabilities, include_raw_html, options)

    deps, base = _site_deps(outcomes)
    deps.extractor = DelayedExtractor(base.outcomes)
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=2)

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=4, max_depth=1),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert [result.final_url for result in response.results] == [seed, target]
    assert records[alias].states[-1] == "failed"
    assert records[alias].reason == "duplicate_final_url"
    assert records[target].states[-1] == "fetched"
    assert response.outcome == "partial"


def test_concurrent_crawl_handles_max_pages_one_and_cancels_all_queued_with_page_limit_reached():
    seed = "https://example.com/docs/start"
    first = "https://example.com/docs/first"
    second = "https://example.com/docs/second"
    deps, extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": first}, {"href": second}]},
            ),
            first: _content(first, body="# First"),
            second: _content(second, body="# Second"),
        }
    )
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=4)

    response = anyio.run(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=1, max_depth=1),
        deps,
    )

    records = {record.url: record for record in response.urls}
    fetched_urls = [call[0][0] for call in extractor.calls]
    assert response.outcome == "limit_reached"
    assert [result.final_url for result in response.results] == [seed]
    assert first not in fetched_urls
    assert second not in fetched_urls
    assert records[first].states[-1] == "cancelled"
    assert records[first].reason == "page_limit_reached"
    assert records[second].states[-1] == "cancelled"
    assert records[second].reason == "page_limit_reached"


def test_concurrent_crawl_robots_refusal_does_not_consume_page_budget():
    seed = "https://example.com/docs/start"
    blocked = "https://example.com/docs/blocked"
    upstream_blocked = "https://example.com/docs/upstream-blocked"
    allowed = "https://example.com/docs/allowed"
    robots = "https://example.com/robots.txt"
    crawl4ai = StubbedCrawl4ai(
        {
            seed: page_answer(
                seed,
                "Start",
                links={
                    "internal": [
                        {"href": blocked},
                        {"href": upstream_blocked},
                        {"href": allowed},
                    ],
                    "external": [],
                },
            ),
            robots: page_answer(
                robots,
                "User-agent: *\nDisallow: /docs/blocked",
                html="User-agent: *\nDisallow: /docs/blocked",
                content_type="text/plain",
            ),
            upstream_blocked: page_answer(upstream_blocked, "Blocked upstream"),
            allowed: page_answer(allowed, "Allowed"),
        },
        closed_to_robots={upstream_blocked},
    )
    deps = fakes.deps(
        extractor=stubbed_extractor(
            crawl4ai,
            concurrency=3,
            per_host_concurrency=3,
            respect_robots_txt=True,
        )
    )
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=3)

    response = anyio.run(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=3, max_depth=1),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert records[blocked].states[-1] == "filtered"
    assert records[blocked].reason == "robots_refused"
    assert blocked not in crawl4ai.sent_at
    assert records[upstream_blocked].states[-1] == "failed"
    assert records[upstream_blocked].reason == "robots_refused"
    assert records[allowed].states[-1] == "fetched"
    assert [result.final_url for result in response.results] == [seed, allowed]
    assert response.outcome == "partial"


def test_concurrent_site_crawl_enforces_429_cooldown_at_dispatch_time():
    from orchestrator.politeness import HostPoliteness

    seed = "https://example.com/docs/start"
    first = "https://example.com/docs/first"
    second = "https://example.com/docs/second"
    third = "https://example.com/docs/third"
    robots = "https://example.com/robots.txt"
    crawl4ai = StubbedCrawl4ai(
        {
            seed: page_answer(
                seed,
                "Start",
                links={
                    "internal": [
                        {"href": first},
                        {"href": second},
                        {"href": third},
                    ],
                    "external": [],
                },
            ),
            robots: page_answer(
                robots,
                "User-agent: *\nAllow: /",
                html="User-agent: *\nAllow: /",
                content_type="text/plain",
            ),
            first: page_answer(
                first,
                "",
                html="",
                status=429,
                success=False,
            ),
            second: page_answer(second, "Second"),
            third: page_answer(third, "Third"),
        },
        seconds={first: 1.0, second: 1.0, third: 1.0},
    )
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=3,
        per_host_concurrency=1,
        timeout_s=25,
    )
    deps = fakes.deps(
        extractor=extractor,
        site_politeness=HostPoliteness(
            default_delay_s=0.5,
            max_jitter_s=0.0,
            max_cooldown_s=60,
        ),
    )
    deps.resource_policy = replace(
        deps.resource_policy,
        crawl_concurrency=3,
        crawl_per_host_concurrency=1,
    )

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=4, max_depth=1),
        deps,
    )

    assert response.stats.pages_succeeded == 3
    assert response.stats.pages_failed == 1
    first_completed_at = crawl4ai.sent_at[first] + 1.0
    assert crawl4ai.sent_at[second] >= first_completed_at + 2.0
    assert crawl4ai.sent_at[third] >= crawl4ai.sent_at[second] + 0.5


@pytest.mark.parametrize(
    ("page_seconds", "crawl_delay", "max_pages"),
    [
        (2.0, 10, 10),
        (2.0, 5, 20),
        (7.0, None, 12),
    ],
    ids=("delay-10-10-pages", "delay-5-20-pages", "slow-7s-12-pages"),
)
def test_crawl_preserves_all_pages_under_robots_crawl_delay_and_slow_responses(
    page_seconds,
    crawl_delay,
    max_pages,
):
    from orchestrator.politeness import HostPoliteness

    seed = "https://example.com/docs/start"
    children = [f"https://example.com/docs/page-{index}" for index in range(1, max_pages)]
    robots = "https://example.com/robots.txt"
    robots_body = (
        f"User-agent: *\nAllow: /\nCrawl-delay: {crawl_delay}"
        if crawl_delay is not None
        else "User-agent: *\nAllow: /"
    )
    answers = {
        seed: page_answer(
            seed,
            "Start",
            links={"internal": [{"href": url} for url in children], "external": []},
        ),
        robots: page_answer(robots, robots_body, html=robots_body, content_type="text/plain"),
        **{url: page_answer(url, f"Page {url}") for url in children},
    }
    seconds = {url: page_seconds for url in children}
    crawl4ai = StubbedCrawl4ai(answers, seconds=seconds)
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=12,
        per_host_concurrency=3,
        timeout_s=25,
    )
    deps = fakes.deps(
        extractor=extractor,
        site_politeness=HostPoliteness(
            default_delay_s=0.5,
            max_jitter_s=0.0,
            max_cooldown_s=300,
        ),
    )

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=max_pages, max_depth=1),
        deps,
    )

    assert response.outcome == "completed"
    assert response.stats.pages_succeeded == max_pages
    assert response.stats.pages_failed == 0
    assert len(response.results) == max_pages


@pytest.mark.parametrize("first_seconds", [0.1, 2.0], ids=("fast-429", "slow-429"))
def test_crawl_recovers_after_429_retry_after_longer_than_page_timeout(first_seconds):
    from orchestrator.politeness import HostPoliteness

    seed = "https://example.com/docs/start"
    children = [f"https://example.com/docs/page-{index}" for index in range(1, 6)]
    robots = "https://example.com/robots.txt"
    answers = {
        seed: page_answer(
            seed,
            "Start",
            links={"internal": [{"href": url} for url in children], "external": []},
        ),
        robots: page_answer(
            robots,
            "User-agent: *\nAllow: /",
            html="User-agent: *\nAllow: /",
            content_type="text/plain",
        ),
        children[0]: {
            **page_answer(children[0], "", html="", status=429, success=False),
            "response_headers": {"Retry-After": "30"},
        },
        **{url: page_answer(url, f"Page {url}") for url in children[1:]},
    }
    crawl4ai = StubbedCrawl4ai(answers, seconds={children[0]: first_seconds})
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=12,
        per_host_concurrency=3,
        timeout_s=25,
    )
    deps = fakes.deps(
        extractor=extractor,
        site_politeness=HostPoliteness(
            default_delay_s=0.5,
            max_jitter_s=0.0,
            max_cooldown_s=300,
        ),
    )

    response, _elapsed = run_in_virtual_time(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=6, max_depth=1),
        deps,
    )

    outcomes = {item.outcome: item.count for item in response.stats.fetch_outcomes}
    assert response.stats.pages_succeeded == 5
    assert response.stats.pages_failed == 1
    assert outcomes.get("rate_limited") == 1
    assert outcomes.get("capacity_unavailable", 0) == 0


def test_waiting_site_crawls_do_not_starve_unrelated_fetches():
    import asyncio

    from orchestrator.politeness import HostPoliteness
    from orchestrator.types import FetchIdentity, FetchOptions

    sites = [f"https://site-{index}.example" for index in range(6)]
    answers = {}
    seconds = {}
    for site in sites:
        seed = f"{site}/docs/start"
        robots = f"{site}/robots.txt"
        children = [f"{site}/docs/p{page}" for page in range(1, 4)]
        answers[seed] = page_answer(
            seed,
            "Start",
            links={"internal": [{"href": url} for url in children], "external": []},
        )
        answers[robots] = page_answer(
            robots,
            "User-agent: *\nAllow: /\nCrawl-delay: 30",
            html="User-agent: *\nAllow: /\nCrawl-delay: 30",
            content_type="text/plain",
        )
        for child in children:
            answers[child] = page_answer(child, f"Child {child}")
            seconds[child] = 1.0
    unrelated = ["https://other-a.example/page", "https://other-b.example/page"]
    for url in unrelated:
        answers[url] = page_answer(url, f"Unrelated {url}")
        seconds[url] = 2.0

    crawl4ai = StubbedCrawl4ai(answers, seconds=seconds)
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=12,
        per_host_concurrency=3,
        timeout_s=25,
    )
    politeness = HostPoliteness(
        default_delay_s=0.5,
        max_jitter_s=0.0,
        max_cooldown_s=300,
    )
    from orchestrator.models import MapRequest
    from orchestrator.resource_policy import ResourcePolicy, RuntimeAdmission

    policy = replace(
        ResourcePolicy(),
        site_crawl_route_deadline_s=180.0,
        map_route_deadline_s=180.0,
    )
    deps = fakes.deps(
        extractor=extractor,
        site_politeness=politeness,
        resource_policy=policy,
        admission=RuntimeAdmission(policy),
    )

    async def exercise():
        crawl_tasks = [
            asyncio.create_task(
                run_crawl(
                    CrawlRequest(url=f"{site}/docs/start", sitemap="skip", max_pages=4, max_depth=1),
                    deps,
                )
            )
            for site in sites[:2]
        ] + [
            asyncio.create_task(
                run_map(
                    MapRequest(url=f"{site}/docs/start", sitemap="skip", max_pages=4, max_depth=1),
                    deps,
                )
            )
            for site in sites[2:]
        ]
        await asyncio.sleep(3.0)
        started = asyncio.get_running_loop().time()
        unrelated_outcomes = await extractor.fetch(
            unrelated,
            frozenset({"markdown"}),
            False,
            FetchOptions(identity=FetchIdentity.REQUESTED_PAGE),
        )
        unrelated_elapsed = asyncio.get_running_loop().time() - started
        await asyncio.gather(*crawl_tasks)
        return unrelated_outcomes, unrelated_elapsed

    (unrelated_outcomes, unrelated_elapsed), _total = run_in_virtual_time(exercise)

    assert [outcome.code for outcome in unrelated_outcomes] == [
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CONTENT,
    ]
    assert unrelated_elapsed <= 3.0


@pytest.mark.parametrize(
    "links_order",
    [
        ("https://example.com/docs/old", "https://example.com/docs/new"),
        ("https://example.com/docs/new", "https://example.com/docs/old"),
    ],
    ids=("redirect-before-target", "target-before-redirect"),
)
def test_concurrent_redirect_preserves_content_when_inflight_target_fails(links_order):
    seed = "https://example.com/docs/start"
    old_url = "https://example.com/docs/old"
    new_url = "https://example.com/docs/new"
    deps, _extractor = _site_deps(
        {
            seed: _content(
                seed,
                body="# Start",
                links={"internal": [{"href": links_order[0]}, {"href": links_order[1]}]},
            ),
            old_url: _content(old_url, final_url=new_url, body="# Rescued New Content"),
            new_url: FetchStageOutcome(
                requested_url=new_url,
                final_url=new_url,
                code=FetchOutcomeCode.UPSTREAM_FAILURE,
                retrieval_method="crawl4ai_browser",
                elapsed_ms=5,
                status_code=500,
            ),
        }
    )
    deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=3)

    response = anyio.run(
        run_crawl,
        CrawlRequest(url=seed, sitemap="skip", max_pages=4, max_depth=1),
        deps,
    )

    records = {record.url: record for record in response.urls}
    assert [result.final_url for result in response.results] == [seed, new_url]
    assert "Rescued New Content" in response.results[1].markdown
    assert records[old_url].states[-1] == "failed"
    assert records[old_url].reason == "duplicate_final_url"
    assert records[new_url].states[-1] == "fetched"
    assert response.outcome == "partial"


def test_concurrent_crawl_redirect_and_frontier_are_independent_of_response_latency():
    import asyncio

    seed = "https://example.com/docs/start"
    url_a = "https://example.com/docs/a"
    url_b = "https://example.com/docs/b"
    url_c = "https://example.com/docs/c"
    url_d = "https://example.com/docs/d"
    outcomes = {
        seed: _content(
            seed,
            body="# Start",
            links={
                "internal": [
                    {"href": url_a},
                    {"href": url_b},
                    {"href": url_c},
                    {"href": url_d},
                ]
            },
        ),
        url_a: _content(url_a, final_url=url_c, body="# C via A"),
        url_b: _content(url_b, body="# B"),
        url_c: _content(url_c, body="# C direct"),
        url_d: _content(url_d, body="# D"),
    }

    def run_with_delays(delays: dict[str, float]):
        class DelayedExtractor(SiteExtractor):
            async def fetch(self, urls, capabilities, include_raw_html, options):
                delay = delays.get(urls[0], 0.0)
                if delay:
                    await asyncio.sleep(delay)
                return await super().fetch(urls, capabilities, include_raw_html, options)

        deps, base = _site_deps(outcomes)
        deps.extractor = DelayedExtractor(base.outcomes)
        deps.resource_policy = replace(deps.resource_policy, crawl_concurrency=2)
        response, _elapsed = run_in_virtual_time(
            run_crawl,
            CrawlRequest(url=seed, sitemap="skip", max_pages=4, max_depth=1),
            deps,
        )
        return response

    fast_a = run_with_delays({url_a: 1.0, url_b: 5.0})
    slow_a = run_with_delays({url_a: 5.0, url_b: 1.0})

    assert fast_a.outcome == slow_a.outcome
    assert [r.final_url for r in fast_a.results] == [r.final_url for r in slow_a.results]
    assert [
        (u.url, tuple(u.states), u.reason) for u in fast_a.urls
    ] == [
        (u.url, tuple(u.states), u.reason) for u in slow_a.urls
    ]
