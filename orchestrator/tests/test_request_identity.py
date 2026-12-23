import asyncio
from urllib.parse import urlsplit

import anyio
import pytest

from orchestrator import fakes
from orchestrator.fetch_pipeline import run_fetch
from orchestrator.models import CrawlRequest, FetchRequest, MapRequest, SearchRequest
from orchestrator.pipeline import run_search
from orchestrator.site_pipeline import run_crawl, run_map
from orchestrator.tests.crawl4ai_stub import (
    BROWSER,
    SITE_API_HOSTS,
    StubbedCrawl4ai,
    crawler,
    page_answer,
    stubbed_extractor,
)
from orchestrator.tests.site_api_samples import READ_INSTEAD, stubbed_sites

PAGE = fakes.FAKE_ARTICLE_URL
FOUND_PAGES = [PAGE, "https://b.test/article"]
SEED = "https://example.com/docs/start"
LINKED = "https://example.com/docs/linked"
LISTED = "https://example.com/docs/listed"
CLOSED = "https://example.com/docs/private/page"
ROBOTS = "https://example.com/robots.txt"
SITEMAP = "https://example.com/sitemap.xml"
SITEMAP_INDEX = "https://example.com/sitemap_index.xml"
SITE_PAGE_REQUESTS = sorted([SEED, LINKED, LISTED, SITEMAP, SITEMAP_INDEX])
SITE_REQUESTS = sorted([*SITE_PAGE_REQUESTS, ROBOTS])


def _site(**options) -> StubbedCrawl4ai:
    rules = "User-agent: *\nDisallow: /docs/private/\nSitemap: /sitemap.xml"
    sitemap = f"<urlset><url><loc>{LISTED}</loc></url><url><loc>{CLOSED}</loc></url></urlset>"
    return StubbedCrawl4ai(
        {
            SEED: page_answer(
                SEED,
                "Start page.",
                links={"internal": [{"href": LINKED}, {"href": CLOSED}], "external": []},
            ),
            ROBOTS: page_answer(ROBOTS, rules, html=rules, content_type="text/plain"),
            SITEMAP: page_answer(
                SITEMAP, sitemap, html=sitemap, content_type="application/xml"
            ),
        },
        **options,
    )


def _deps(crawl4ai: StubbedCrawl4ai, respects_robots: bool = True, **overrides):
    return fakes.deps(
        extractor=stubbed_extractor(crawl4ai, respect_robots_txt=respects_robots),
        **overrides,
    )


async def _map(deps, seed=SEED):
    response = await run_map(MapRequest(url=seed, max_pages=5), deps)
    return response, [(record.url, record.reason) for record in response.urls if record.reason]


async def _crawl(deps, seed=SEED):
    response = await run_crawl(CrawlRequest(url=seed, max_pages=5), deps)
    return response, [(record.url, record.reason) for record in response.urls if record.reason]


each_robots_setting = pytest.mark.parametrize(
    "respects_robots", (True, False), ids=("robots-respected", "robots-ignored")
)
each_site_operation = pytest.mark.parametrize(
    "site_operation", (_map, _crawl), ids=("map", "crawl")
)


@each_robots_setting
def test_search_opens_the_pages_it_found_like_a_browser(respects_robots):
    crawl4ai = StubbedCrawl4ai()

    response = anyio.run(
        run_search, SearchRequest(query="article"), _deps(crawl4ai, respects_robots)
    )

    assert response.stats.urls_crawled_ok == 2
    assert crawl4ai.urls_by_identity() == {BROWSER: FOUND_PAGES}


@each_robots_setting
def test_fetch_opens_its_pages_like_a_browser(respects_robots):
    crawl4ai = StubbedCrawl4ai()

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=FOUND_PAGES),
        _deps(crawl4ai, respects_robots),
    )

    assert response.stats.succeeded == 2
    assert crawl4ai.urls_by_identity() == {BROWSER: FOUND_PAGES}


def _waits(crawl4ai: StubbedCrawl4ai) -> set[float | None]:
    return {
        payload["crawler_config"]["params"].get("delay_before_return_html")
        for payload in crawl4ai.payloads
    }


@pytest.mark.parametrize(
    ("run", "request_model"),
    (
        (run_search, SearchRequest(query="article")),
        (run_fetch, FetchRequest(urls=FOUND_PAGES)),
    ),
    ids=("search", "fetch"),
)
def test_a_requested_page_gets_a_second_to_add_its_text(run, request_model):
    crawl4ai = StubbedCrawl4ai()

    anyio.run(run, request_model, _deps(crawl4ai))

    assert crawl4ai.urls_by_identity() == {BROWSER: FOUND_PAGES}
    assert _waits(crawl4ai) == {1.0}


@each_site_operation
def test_site_operation_reads_a_page_when_it_has_loaded(site_operation):
    crawl4ai = _site()

    anyio.run(site_operation, _deps(crawl4ai))

    assert _waits(crawl4ai) == {None}


@each_robots_setting
@each_site_operation
def test_site_operation_names_the_crawler_in_every_request(site_operation, respects_robots):
    crawl4ai = _site()

    response, _refused = anyio.run(site_operation, _deps(crawl4ai, respects_robots))

    assert response.stats.pages_succeeded == 3
    assert response.stats.robots_documents_attempted == 1
    assert response.stats.sitemap_documents == 1
    expected = (
        {crawler(True): SITE_PAGE_REQUESTS, crawler(False): [ROBOTS]}
        if respects_robots
        else {crawler(False): SITE_REQUESTS}
    )
    assert crawl4ai.urls_by_identity() == expected


@each_site_operation
def test_robots_txt_fetches_without_crawl4ai_robots_self_check_and_keeps_crawler_agent(
    site_operation,
):
    crawl4ai = _site(closed_to_robots={ROBOTS})

    response, refused = anyio.run(site_operation, _deps(crawl4ai, respects_robots=True))

    assert response.stats.robots_state == "available"
    assert response.stats.pages_succeeded == 3
    assert refused == [(CLOSED, "robots_refused")]
    assert crawl4ai.urls_by_identity() == {
        crawler(True): SITE_PAGE_REQUESTS,
        crawler(False): [ROBOTS],
    }


@each_robots_setting
@each_site_operation
def test_site_operation_opens_no_page_that_its_own_robots_check_refuses(
    site_operation, respects_robots
):
    crawl4ai = _site()

    response, refused = anyio.run(site_operation, _deps(crawl4ai, respects_robots))

    assert refused == [(CLOSED, "robots_refused")]
    assert response.stats.robots_state == "available"
    assert CLOSED not in crawl4ai.sent_at


@each_site_operation
def test_site_operation_ends_at_a_first_page_that_is_closed_to_robots(site_operation):
    crawl4ai = _site(closed_to_robots={SEED})

    response, refused = anyio.run(site_operation, _deps(crawl4ai))

    assert response.outcome == "robots_refused"
    assert (SEED, "robots_refused") in refused
    assert response.stats.pages_succeeded == 0
    assert crawl4ai.urls_by_identity() == {crawler(): [SEED]}


@each_site_operation
@pytest.mark.parametrize("seed", READ_INSTEAD)
def test_site_operation_never_reads_a_site_api(site_operation, seed):
    crawl4ai = stubbed_sites()

    response, _refused = anyio.run(site_operation, _deps(crawl4ai), seed)

    assert response.stats.pages_succeeded == 1
    assert seed in crawl4ai.sent_at
    assert not any(urlsplit(url).hostname in SITE_API_HOSTS for url in crawl4ai.addresses)
    assert crawl4ai.urls_by_identity()[crawler(False)] == [
        f"{urlsplit(seed).scheme}://{urlsplit(seed).netloc}/robots.txt"
    ]
    assert set(crawl4ai.urls_by_identity()) == {crawler(True), crawler(False)}


def test_fetch_reads_a_page_that_is_closed_to_robots():
    crawl4ai = StubbedCrawl4ai(closed_to_robots={PAGE})

    response = anyio.run(
        run_fetch, FetchRequest(urls=[PAGE]), _deps(crawl4ai)
    )

    assert response.results[0].outcome == "content"
    assert f"Text of {PAGE}" in response.results[0].markdown


def test_search_cites_a_page_that_is_closed_to_robots():
    crawl4ai = StubbedCrawl4ai(closed_to_robots={PAGE})

    response = anyio.run(run_search, SearchRequest(query="article"), _deps(crawl4ai))

    assert {item.requested_url: item.outcome for item in response.stats.fetch_outcomes} == (
        dict.fromkeys(FOUND_PAGES, "content")
    )
    assert PAGE in {citation.url for citation in response.citations}


def test_search_fetch_and_crawl_at_once_keep_their_identities():
    crawl4ai = _site()
    deps = _deps(crawl4ai)
    fetched = "https://example.com/docs/fetched"

    async def exercise():
        await asyncio.gather(
            _crawl(deps),
            run_fetch(FetchRequest(urls=[fetched]), deps),
            run_search(SearchRequest(query="article"), deps),
        )

    anyio.run(exercise)

    assert crawl4ai.urls_by_identity() == {
        BROWSER: sorted([*FOUND_PAGES, fetched]),
        crawler(True): SITE_PAGE_REQUESTS,
        crawler(False): [ROBOTS],
    }
