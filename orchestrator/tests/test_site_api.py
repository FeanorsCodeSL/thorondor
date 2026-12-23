import asyncio
from dataclasses import replace
from urllib.parse import urlsplit

import anyio
import httpx
import pytest

from orchestrator import fakes
from orchestrator.fetch_pipeline import run_fetch
from orchestrator.models import FetchRequest, SearchRequest
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.page_cache import DisabledPageCache, SqlitePageCache
from orchestrator.pipeline import run_search
from orchestrator.resource_policy import ResourcePolicy
from orchestrator.tests.crawl4ai_stub import (
    BROWSER,
    NEVER,
    SITE_API_HOSTS,
    StubbedCrawl4ai,
    json_answer,
    json_text_answer,
    page_answer,
    stubbed_extractor,
)
from orchestrator.tests.site_api_samples import (
    ANSWER_API,
    ANSWER_URL,
    BY_VOTES,
    GITHUB_LIMIT,
    GITHUB_NOT_FOUND,
    NOTHING_FOUND,
    QUESTION_API,
    QUESTION_TEXT,
    QUESTION_TITLE,
    QUESTION_URL,
    READ_INSTEAD,
    README_API,
    README_TEXT,
    REPOSITORY_URL,
    SHORT_QUESTION_URL,
    STACK_EXCHANGE_LIMIT,
    answer_ids_in,
    readme_of,
    stored,
    stored_answers,
    stored_question,
    stubbed_sites,
)
from orchestrator.tests.test_pipeline import _StaticDiscovery
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import FetchIdentity, FetchOptions, FetchStageOutcome
from orchestrator.url_identity import document_id_for

MARKDOWN = frozenset({"markdown"})
ALLOWED = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE, allow_site_api=True)
NOT_ALLOWED = replace(ALLOWED, allow_site_api=False)
INTERNAL_URL = "https://internal.test/admin"
OTHER_PAGE = "https://a.test/page"
TEXT_OF = {
    QUESTION_URL: QUESTION_TEXT,
    SHORT_QUESTION_URL: QUESTION_TEXT,
    ANSWER_URL: QUESTION_TEXT,
    REPOSITORY_URL: README_TEXT,
}
VOTES_WATCH = {
    "target": {"css": "#votes"},
    "expected": {"text": "19"},
    "desired": {"text": "20"},
}
REQUESTS_FOR_MORE_THAN_THE_TEXT = {
    "raw-html": {"capabilities": ["markdown", "raw_html"]},
    "links": {"structured_formats": ["links"]},
    "tables": {"structured_formats": ["tables"]},
    "json-ld": {"structured_formats": ["json_ld"]},
    "json-schema": {
        "structured_formats": ["json_schema"],
        "extraction_schema": {"type": "object", "properties": {"votes": {"type": "integer"}}},
    },
    "watch": {"watch": VOTES_WATCH},
    "no-markdown": {"capabilities": ["links", "metadata"]},
}
CHALLENGE = "Blocked by anti-bot protection: Cloudflare JS challenge"
each_mapped_page = pytest.mark.parametrize("url", READ_INSTEAD)


async def _is_not_internal(url: str) -> bool:
    return urlsplit(url).hostname != "internal.test"


def _fetch(
    crawl4ai: StubbedCrawl4ai,
    urls: list[str],
    options: FetchOptions = ALLOWED,
    **extractor: object,
) -> list[FetchStageOutcome]:
    values = {"url_safety": _is_not_internal, **extractor}
    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, **values).fetch, urls, MARKDOWN, False, options
    )
    return outcomes


def _deps(crawl4ai: StubbedCrawl4ai, **overrides):
    return fakes.deps(extractor=stubbed_extractor(crawl4ai), **overrides)


def _run_fetch(crawl4ai: StubbedCrawl4ai, *urls: str, deps=None, **request: object):
    response = anyio.run(
        run_fetch, FetchRequest(urls=list(urls), **request), deps or _deps(crawl4ai)
    )
    return response.results


def _page_timeout_ms(sent_at: float):
    return pytest.approx(1000 * min(15, 25 - sent_at - 1), abs=1)


def _broken_connection(_url: str) -> httpx.Response:
    raise httpx.ConnectError("connection broken")


FAILED_ADDRESSES = {
    "deleted question": (QUESTION_URL, {QUESTION_API: json_answer(NOTHING_FOUND)}),
    "deleted question of a short address": (
        SHORT_QUESTION_URL,
        {QUESTION_API: json_answer(NOTHING_FOUND)},
    ),
    "unknown answer": (ANSWER_URL, {ANSWER_API: json_answer(NOTHING_FOUND)}),
    "answer to a deleted question": (ANSWER_URL, {QUESTION_API: json_answer(NOTHING_FOUND)}),
    "Stack Exchange allowance used up": (
        QUESTION_URL,
        {QUESTION_API: json_answer(STACK_EXCHANGE_LIMIT, status=400)},
    ),
    "Stack Exchange throttles": (
        QUESTION_URL,
        {QUESTION_API: json_answer(STACK_EXCHANGE_LIMIT, status=429)},
    ),
    "allowance used up after the first request": (
        ANSWER_URL,
        {QUESTION_API: json_answer(STACK_EXCHANGE_LIMIT, status=400)},
    ),
    "missing README": (REPOSITORY_URL, {README_API: json_answer(GITHUB_NOT_FOUND, status=404)}),
    "GitHub allowance used up": (
        REPOSITORY_URL,
        {README_API: json_answer(GITHUB_LIMIT, status=403)},
    ),
    "GitHub throttles": (REPOSITORY_URL, {README_API: json_answer(GITHUB_LIMIT, status=429)}),
    "README too large for the answer": (
        REPOSITORY_URL,
        {README_API: json_answer(readme_of(b"", encoding="none", size=2_000_000))},
    ),
    "README is an image": (
        REPOSITORY_URL,
        {README_API: json_answer(readme_of(b"\x89PNG\r\n\x1a\n\xff\xfe\x00\x00"))},
    ),
    "HTML instead of JSON": (QUESTION_URL, {QUESTION_API: lambda url: page_answer(url, "Hello")}),
    "JSON that stops halfway": (QUESTION_URL, {QUESTION_API: json_text_answer('{"items": [')}),
    "JSON nested too deeply": (QUESTION_URL, {QUESTION_API: json_text_answer("[" * 100_000)}),
    "empty text": (REPOSITORY_URL, {README_API: json_text_answer("")}),
    "unexpected JSON": (QUESTION_URL, {QUESTION_API: json_answer(["items"])}),
    "page of the interface that did not load": (
        QUESTION_URL,
        {
            QUESTION_API: json_text_answer(
                "", success=False, status=None, error_message="Timeout 15000ms exceeded."
            )
        },
    ),
    "challenge of the interface": (
        QUESTION_URL,
        {QUESTION_API: json_text_answer("", success=False, status=403, error_message=CHALLENGE)},
    ),
    "redirect to a refused address": (
        REPOSITORY_URL,
        {README_API: json_answer(stored("github-readme"), redirected_url=INTERNAL_URL)},
    ),
    "redirect of the second address": (
        ANSWER_URL,
        {
            QUESTION_API: json_answer(
                stored("stack-exchange-question"), redirected_url=INTERNAL_URL
            )
        },
    ),
    "answer of Crawl4AI without results": (
        QUESTION_URL,
        {QUESTION_API: lambda _url: {"results": []}},
    ),
    "failure of Crawl4AI": (QUESTION_URL, {QUESTION_API: lambda _url: httpx.Response(500)}),
    "limit of Crawl4AI": (QUESTION_URL, {QUESTION_API: lambda _url: httpx.Response(429)}),
    "broken connection": (QUESTION_URL, {QUESTION_API: _broken_connection}),
}
each_failed_address = pytest.mark.parametrize(
    ("url", "answers"), FAILED_ADDRESSES.values(), ids=FAILED_ADDRESSES
)


@each_mapped_page
def test_page_is_read_at_its_machine_readable_address(url):
    crawl4ai = stubbed_sites()

    outcome = _fetch(crawl4ai, [url])[0]

    assert crawl4ai.addresses == READ_INSTEAD[url]
    assert crawl4ai.urls_by_identity() == {BROWSER: sorted(READ_INSTEAD[url])}
    assert outcome.code == FetchOutcomeCode.CONTENT
    assert outcome.retrieval_method == "site_api"
    assert TEXT_OF[url] in outcome.page.markdown


@each_mapped_page
def test_page_of_a_site_api_carries_the_normal_address_and_no_html(url):
    outcome = _fetch(stubbed_sites(), [url])[0]

    assert outcome.retrieval_method == "site_api"
    assert (outcome.requested_url, outcome.final_url) == (url, url)
    page = outcome.page
    assert (page.url, page.requested_url, page.final_url) == (url, url, url)
    assert page.html is None and page.raw_html is None
    assert page.title == outcome.title
    assert not any(host in repr(outcome) for host in SITE_API_HOSTS)


@pytest.mark.parametrize(
    "options",
    (NOT_ALLOWED, replace(ALLOWED, identity=FetchIdentity.SITE_CRAWLER)),
    ids=("requested-page-without-permission", "site-crawler-with-permission"),
)
@each_mapped_page
def test_only_a_requested_page_with_permission_is_read_at_a_site_api(url, options):
    crawl4ai = stubbed_sites()

    outcome = _fetch(crawl4ai, [url], options)[0]

    assert crawl4ai.addresses == [url]
    assert outcome.retrieval_method == "crawl4ai_browser"
    assert outcome.page.markdown == f"Text of {url}"


@pytest.mark.parametrize(
    "url",
    (
        OTHER_PAGE,
        "https://stackoverflow.com/questions/tagged/python",
        "https://stackoverflow.com/users/7001/a-reader",
        "https://stackoverflow.com.evil.test/questions/7001",
        "https://reader:secret@stackoverflow.com/questions/7001",
        f"{REPOSITORY_URL}/issues/12",
        "https://github.com/orgs/example-org",
    ),
)
def test_permission_for_a_site_api_changes_nothing_for_another_page(url):
    allowed, plain = StubbedCrawl4ai(), StubbedCrawl4ai()

    outcomes = _fetch(allowed, [url]), _fetch(plain, [url], NOT_ALLOWED)

    assert allowed.payloads == plain.payloads
    assert outcomes[0] == outcomes[1]


@pytest.mark.parametrize(
    "shape",
    (
        {"formatter": '<div class="json-formatter-container"></div>'},
        {
            "success": False,
            "error_message": "Blocked by anti-bot protection: "
            "Structural: minimal_text on small page (301 bytes, 160 chars visible)",
        },
    ),
    ids=("json-formatter", "marked-for-little-text"),
)
def test_short_question_about_a_captcha_is_read_from_every_shape_of_the_answer(shape):
    text = "Why does </pre> &amp;nbsp; end my captcha?\xa0It is <b>short</b>."
    question = stored_question(
        title="Captcha?",
        body_markdown=text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        answers=[],
    )
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(question, **shape)})

    outcome = _fetch(crawl4ai, [QUESTION_URL])[0]

    assert outcome.retrieval_method == "site_api"
    assert text in outcome.page.markdown


def test_answer_that_moved_within_the_site_api_is_used():
    crawl4ai = stubbed_sites(
        {
            README_API: json_answer(
                stored("github-readme"),
                redirected_url="https://api.github.com/repositories/12/readme",
            )
        }
    )

    outcome = _fetch(crawl4ai, [REPOSITORY_URL])[0]

    assert (outcome.retrieval_method, outcome.final_url) == ("site_api", REPOSITORY_URL)
    assert outcome.page.final_url == REPOSITORY_URL
    assert crawl4ai.addresses == [README_API]


@each_failed_address
def test_failed_address_leads_to_the_normal_page_after_one_attempt(url, answers):
    crawl4ai, plain = stubbed_sites(answers), stubbed_sites()
    failed_at = next(iter(answers))
    attempts = READ_INSTEAD[url][: READ_INSTEAD[url].index(failed_at) + 1]

    outcome = _fetch(crawl4ai, [url])[0]

    assert crawl4ai.addresses == [*attempts, url]
    assert outcome == _fetch(plain, [url], NOT_ALLOWED)[0]
    assert outcome.retrieval_method == "crawl4ai_browser"


def test_address_whose_answer_is_over_the_answer_limit_leads_to_the_normal_page():
    crawl4ai = stubbed_sites({README_API: json_answer(readme_of(b"x" * 20_000))})

    outcome = _fetch(crawl4ai, [REPOSITORY_URL], max_crawl_response_bytes=10_000)[0]

    assert crawl4ai.addresses == [README_API, REPOSITORY_URL]
    assert (outcome.code, outcome.retrieval_method) == (
        FetchOutcomeCode.CONTENT,
        "crawl4ai_browser",
    )


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (
            page_answer(QUESTION_URL, "", status=403, success=False, error_message=CHALLENGE),
            FetchOutcomeCode.CHALLENGE,
        ),
        (
            page_answer(QUESTION_URL, "Admin", redirected_url=INTERNAL_URL),
            FetchOutcomeCode.UNSAFE_REDIRECT,
        ),
    ],
    ids=("challenge", "unsafe-redirect"),
)
def test_failure_of_the_normal_page_after_a_failed_address_is_reported_as_usual(answer, expected):
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(NOTHING_FOUND), QUESTION_URL: answer})

    outcome = _fetch(crawl4ai, [QUESTION_URL])[0]

    assert crawl4ai.addresses == [QUESTION_API, QUESTION_URL]
    assert (outcome.code, outcome.page) == (expected, None)
    assert outcome.retrieval_method == "crawl4ai_browser"


@pytest.mark.parametrize(
    "damage",
    (
        {"score": None},
        {"score": "88"},
        {"body_markdown": None},
        {"answer_id": None},
        None,
        "text",
    ),
    ids=repr,
)
def test_damaged_answer_beside_good_ones_never_costs_the_page(damage):
    answers = stored_answers()
    answers[2] = {**answers[2], **damage} if isinstance(damage, dict) else damage
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(stored_question(answers=answers))})

    outcome = _fetch(crawl4ai, [QUESTION_URL])[0]

    assert crawl4ai.addresses[0] == QUESTION_API
    assert outcome.code == FetchOutcomeCode.CONTENT


@each_mapped_page
def test_normal_page_is_read_when_the_url_check_refuses_the_address(url):
    asked = []

    async def refuses_the_site_apis(checked):
        asked.append(urlsplit(checked).hostname)
        return asked[-1] not in SITE_API_HOSTS

    crawl4ai = stubbed_sites()

    outcome = _fetch(crawl4ai, [url], url_safety=refuses_the_site_apis)[0]

    assert SITE_API_HOSTS & set(asked)
    assert crawl4ai.addresses == [url]
    assert (outcome.code, outcome.retrieval_method) == (
        FetchOutcomeCode.CONTENT,
        "crawl4ai_browser",
    )


def test_normal_page_is_read_when_the_url_check_of_the_address_fails():
    asked = []

    async def failing(checked):
        asked.append(checked)
        raise OSError("no name service")

    crawl4ai = stubbed_sites()

    outcome = _fetch(crawl4ai, [QUESTION_URL], url_safety=failing)[0]

    assert len(asked) == 1
    assert crawl4ai.addresses == [QUESTION_URL]
    assert outcome.code == FetchOutcomeCode.CONTENT


@pytest.mark.parametrize(
    ("url", "seconds"),
    [
        (QUESTION_URL, {QUESTION_API: NEVER}),
        (REPOSITORY_URL, {README_API: NEVER}),
        (ANSWER_URL, {ANSWER_API: NEVER}),
        (ANSWER_URL, {ANSWER_API: 3, QUESTION_API: NEVER}),
    ],
    ids=("question", "readme", "answer", "question-of-an-answer"),
)
def test_address_that_never_answers_leaves_the_normal_page_ten_seconds(url, seconds):
    crawl4ai = stubbed_sites(seconds={**seconds, url: 10})

    outcome = _fetch(crawl4ai, [url], timeout_s=25)[0]

    assert crawl4ai.addresses == [*seconds, url]
    assert crawl4ai.page_timeouts[url] >= 10_000
    assert crawl4ai.page_timeouts[url] == _page_timeout_ms(sent_at=crawl4ai.sent_at[url])
    assert (outcome.code, outcome.retrieval_method) == (
        FetchOutcomeCode.CONTENT,
        "crawl4ai_browser",
    )


@pytest.mark.parametrize("waited_s", (10, 20))
def test_address_that_never_answers_leaves_a_late_page_its_turn(waited_s):
    crawl4ai = stubbed_sites(seconds={OTHER_PAGE: waited_s, QUESTION_API: NEVER})

    outcomes = _fetch(crawl4ai, [OTHER_PAGE, QUESTION_URL], concurrency=1, timeout_s=25)

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
    assert crawl4ai.addresses[-1] == QUESTION_URL
    assert crawl4ai.page_timeouts[QUESTION_URL] == _page_timeout_ms(
        sent_at=crawl4ai.sent_at[QUESTION_URL]
    )
    assert outcomes[1].retrieval_method == "crawl4ai_browser"


def test_page_with_too_little_time_for_both_is_read_at_its_normal_address():
    crawl4ai = stubbed_sites(seconds={OTHER_PAGE: 21})

    outcomes = _fetch(crawl4ai, [OTHER_PAGE, QUESTION_URL], concurrency=1, timeout_s=25)

    assert crawl4ai.addresses == [OTHER_PAGE, QUESTION_URL]
    assert outcomes[1].code == FetchOutcomeCode.CONTENT


@pytest.mark.parametrize(
    ("url", "seconds"),
    [
        (ANSWER_URL, {ANSWER_API: 3, QUESTION_API: 3}),
        (REPOSITORY_URL, {README_API: 3}),
        (REPOSITORY_URL, {OTHER_PAGE: 10, README_API: 1}),
    ],
    ids=("two-slow-addresses", "slow-address", "page-that-waited-for-a-slot"),
)
def test_address_that_answers_in_seconds_is_used(url, seconds):
    crawl4ai = stubbed_sites(seconds=seconds)

    outcomes = _fetch(crawl4ai, [OTHER_PAGE, url], concurrency=1, timeout_s=25)

    assert outcomes[1].retrieval_method == "site_api"
    assert url not in crawl4ai.addresses


def test_normal_page_without_an_answer_at_the_deadline_is_an_upstream_timeout():
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(NOTHING_FOUND)}, {QUESTION_URL: NEVER})

    outcomes = _fetch(crawl4ai, [QUESTION_URL, OTHER_PAGE], timeout_s=25)

    assert crawl4ai.addresses.count(QUESTION_API) == 1
    assert [(outcome.code, outcome.retrieval_method) for outcome in outcomes] == [
        (FetchOutcomeCode.UPSTREAM_TIMEOUT, "crawl4ai_browser"),
        (FetchOutcomeCode.CONTENT, "crawl4ai_browser"),
    ]


def test_one_slot_is_enough_for_addresses_and_their_normal_pages():
    urls = [ANSWER_URL, REPOSITORY_URL, OTHER_PAGE]
    crawl4ai = stubbed_sites({README_API: json_answer(GITHUB_NOT_FOUND, status=404)})

    outcomes = _fetch(crawl4ai, urls, concurrency=1, per_host_concurrency=1)

    assert [(outcome.requested_url, outcome.retrieval_method) for outcome in outcomes] == [
        (ANSWER_URL, "site_api"),
        (REPOSITORY_URL, "crawl4ai_browser"),
        (OTHER_PAGE, "crawl4ai_browser"),
    ]
    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 3


@pytest.mark.parametrize(
    ("concurrency", "per_host_concurrency", "most_open"), [(2, 6, 2), (6, 1, 1)]
)
def test_addresses_take_the_slots_of_every_page(concurrency, per_host_concurrency, most_open):
    questions = range(7001, 7007)
    apis = [QUESTION_API.replace("7001", str(number)) for number in questions]
    crawl4ai = StubbedCrawl4ai(
        dict.fromkeys(apis, json_answer(stored("stack-exchange-question"))),
        dict.fromkeys(apis, 1),
    )

    outcomes = _fetch(
        crawl4ai,
        [f"https://stackoverflow.com/questions/{number}" for number in questions],
        concurrency=concurrency,
        per_host_concurrency=per_host_concurrency,
    )

    assert [outcome.retrieval_method for outcome in outcomes] == ["site_api"] * 6
    assert crawl4ai.most_open_requests == most_open


def test_fetch_returns_the_text_of_a_site_api_under_the_normal_address():
    crawl4ai = stubbed_sites()

    results = _run_fetch(crawl4ai, *READ_INSTEAD)

    assert not any(url in crawl4ai.addresses for url in READ_INSTEAD)
    for url, result in zip(READ_INSTEAD, results, strict=True):
        assert (result.outcome, result.retrieval_method) == ("content", "site_api")
        assert (result.requested_url, result.final_url) == (url, url)
        assert TEXT_OF[url] in result.markdown
        assert result.raw_html is None
        assert not any(host in result.model_dump_json() for host in SITE_API_HOSTS)
    assert [result.title for result in results[:3]] == [QUESTION_TITLE] * 3
    assert results[3].markdown == README_TEXT


@pytest.mark.parametrize("cached", (False, True), ids=("no-page-cache", "page-cache"))
@pytest.mark.parametrize(
    "request_fields",
    REQUESTS_FOR_MORE_THAN_THE_TEXT.values(),
    ids=REQUESTS_FOR_MORE_THAN_THE_TEXT,
)
def test_fetch_that_asks_for_more_than_the_text_reads_the_normal_page(
    tmp_path, request_fields, cached
):
    crawl4ai = stubbed_sites()
    page_cache = SqlitePageCache(str(tmp_path / "pages.sqlite3")) if cached else DisabledPageCache()
    deps = _deps(crawl4ai, page_cache=page_cache, page_cache_raw_html_enabled=True)

    result = _run_fetch(crawl4ai, QUESTION_URL, deps=deps, **request_fields)[0]

    assert crawl4ai.addresses == [QUESTION_URL]
    assert (result.outcome, result.retrieval_method) == ("content", "crawl4ai_browser")


def test_watch_finds_its_element_after_the_page_was_stored_from_a_site_api(tmp_path):
    html = '<html><body><p>Nineteen votes.</p><span id="votes">19</span></body></html>'
    crawl4ai = stubbed_sites({QUESTION_URL: page_answer(QUESTION_URL, "19", html=html)})
    deps = _deps(crawl4ai, page_cache=SqlitePageCache(str(tmp_path / "pages.sqlite3")))

    read = _run_fetch(crawl4ai, QUESTION_URL, deps=deps)[0]
    watched = _run_fetch(crawl4ai, QUESTION_URL, deps=deps, watch=VOTES_WATCH)[0]

    assert (read.retrieval_method, watched.retrieval_method) == ("site_api", "crawl4ai_browser")
    assert crawl4ai.addresses == [QUESTION_API, QUESTION_URL]
    assert (watched.watch.resolution, watched.watch.current.text) == ("found", "19")


def test_stored_page_keeps_how_it_was_read(tmp_path):
    path = str(tmp_path / "pages.sqlite3")
    first, second = stubbed_sites(), stubbed_sites()

    stored_page, served = (
        _run_fetch(
            crawl4ai, ANSWER_URL, deps=_deps(crawl4ai, page_cache=SqlitePageCache(path))
        )[0]
        for crawl4ai in (first, second)
    )

    assert (stored_page.cache.reason, stored_page.retrieval_method) == ("miss", "site_api")
    assert (served.cache.state, served.retrieval_method) == ("fresh", "site_api")
    assert (served.requested_url, served.final_url) == (ANSWER_URL, ANSWER_URL)
    assert (served.title, served.markdown) == (stored_page.title, stored_page.markdown)
    assert (first.addresses, second.addresses) == ([ANSWER_API, QUESTION_API], [])


def test_refresh_of_a_stored_page_in_the_background_reads_the_site_api(tmp_path):
    crawl4ai = stubbed_sites()
    deps = _deps(
        crawl4ai,
        page_cache=SqlitePageCache(str(tmp_path / "pages.sqlite3")),
        page_cache_ttl_s=0,
    )

    async def read_a_stale_page_and_finish_its_refresh():
        await run_fetch(FetchRequest(urls=[QUESTION_URL]), deps)
        stale = await run_fetch(
            FetchRequest(urls=[QUESTION_URL], stale_while_revalidate=True), deps
        )
        await asyncio.gather(*(asyncio.all_tasks() - {asyncio.current_task()}))
        return stale.results[0]

    stale = anyio.run(read_a_stale_page_and_finish_its_refresh)

    assert (stale.cache.reason, stale.retrieval_method) == ("refresh_started", "site_api")
    assert crawl4ai.addresses == [QUESTION_API, QUESTION_API]


def test_requested_page_that_the_url_check_refuses_is_read_nowhere():
    crawl4ai = stubbed_sites()
    deps = _deps(
        crawl4ai, crawl_url_safety=lambda url: urlsplit(url).hostname in SITE_API_HOSTS
    )

    results = _run_fetch(crawl4ai, QUESTION_URL, REPOSITORY_URL, deps=deps)

    assert [result.outcome for result in results] == ["unsafe_target"] * 2
    assert crawl4ai.addresses == []


@pytest.mark.parametrize(
    ("max_content_bytes", "expected"), [(6_500, "content"), (4_000, "content_too_large")]
)
def test_content_limit_of_a_fetch_counts_the_text_that_was_built(max_content_bytes, expected):
    answers = [
        {**answer, "body_markdown": answer["body_markdown"] + "x" * 1_000}
        for answer in stored_answers()
        for _copy in range(3)
    ]
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(stored_question(answers=answers))})
    deps = _deps(crawl4ai, resource_policy=ResourcePolicy(max_content_bytes=max_content_bytes))

    result = _run_fetch(crawl4ai, QUESTION_URL, deps=deps)[0]

    assert (result.outcome, result.retrieval_method) == (expected, "site_api")
    assert crawl4ai.addresses == [QUESTION_API]


def test_search_cites_the_normal_address_of_what_it_read_at_a_site_api():
    urls = [QUESTION_URL, REPOSITORY_URL]
    crawl4ai = stubbed_sites()

    response = anyio.run(
        run_search,
        SearchRequest(query="tide buffer", include_raw_markdown=True),
        _deps(crawl4ai, discovery=_StaticDiscovery(urls)),
    )

    assert sorted(crawl4ai.addresses) == sorted([QUESTION_API, README_API])
    assert {
        (item.requested_url, item.final_url, item.outcome, item.retrieval_method)
        for item in response.stats.fetch_outcomes
    } == {(url, url, "content", "site_api") for url in urls}
    assert response.stats.markdown_blocks_dropped == 0
    assert not any(host in response.model_dump_json() for host in SITE_API_HOSTS)
    citations = {citation.url: citation for citation in response.citations}
    texts = {item.citation_id: item for item in response.raw_markdown}
    assert set(citations) == set(urls)
    assert citations[QUESTION_URL].title == QUESTION_TITLE
    for url, citation in citations.items():
        text = texts[citation.id]
        assert TEXT_OF[url] in text.cleaned_markdown
        assert text.markdown.strip() == text.cleaned_markdown
        assert citation.document_id == document_id_for(url, text.cleaned_markdown)


def test_search_limited_to_a_site_still_reads_its_site_api():
    crawl4ai = stubbed_sites()

    response = anyio.run(
        run_search,
        SearchRequest(query="tide buffer", domains=["stackoverflow.com"]),
        _deps(crawl4ai, discovery=_StaticDiscovery([QUESTION_URL, REPOSITORY_URL])),
    )

    assert crawl4ai.addresses == [QUESTION_API]
    assert [citation.url for citation in response.citations] == [QUESTION_URL]
    assert answer_ids_in(response.passages[0].text) == [7102, *BY_VOTES[:4]]


def test_search_reads_the_normal_page_of_a_deleted_question():
    crawl4ai = stubbed_sites({QUESTION_API: json_answer(NOTHING_FOUND)})

    response = anyio.run(
        run_search,
        SearchRequest(query="tide buffer"),
        _deps(crawl4ai, discovery=_StaticDiscovery([QUESTION_URL])),
    )

    assert crawl4ai.addresses == [QUESTION_API, QUESTION_URL]
    assert response.stats.fetch_outcomes[0].retrieval_method == "crawl4ai_browser"
    assert [citation.url for citation in response.citations] == [QUESTION_URL]


def test_a_machine_readable_address_is_read_without_a_wait():
    crawl4ai = stubbed_sites()

    outcomes = _fetch(crawl4ai, [QUESTION_URL], replace(ALLOWED, settle_s=1.0))

    assert [outcome.retrieval_method for outcome in outcomes] == ["site_api"]
    assert crawl4ai.payloads
    for payload in crawl4ai.payloads:
        assert "delay_before_return_html" not in payload["crawler_config"]["params"]
