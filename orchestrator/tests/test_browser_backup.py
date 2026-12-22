import asyncio
import contextlib
import logging

import pytest

from orchestrator.clients.browser_discovery import BrowserDiscovery
from orchestrator.models import MapRequest, SearchRequest
from orchestrator.observability import query_hash
from orchestrator.pipeline import SearchDependencyUnavailable, run_search
from orchestrator.site_pipeline import run_map
from orchestrator.source_schedule import BROWSER_SOURCE
from orchestrator.tests.crawl4ai_stub import (
    NEVER,
    RESULT_PAGE_ADDRESS,
    stubbed_extractor,
)
from orchestrator.tests.discovery_stub import (
    ENGINES,
    PAUSE_AFTER_AN_ENGINE_S,
    REFUSAL,
    REST_S,
    STAGE_DEADLINE_S,
    FixedPlanner,
    assert_waited,
    discovery_deps,
    make_schedule,
    make_sources,
    refuse,
    virtual_now,
)
from orchestrator.tests.duckduckgo_stub import (
    BROWSER_BACKUP,
    EMPTY_LIST,
    FAILURES,
    OTHER_FAILURES,
    REFUSALS,
    TIMED_OUT,
    opened_result_pages,
    page_of,
    questions_of_the_browser,
    shown,
    stubbed_browser_page,
)
from orchestrator.tests.searxng_stub import (
    CLOCK_TOLERANCE_S,
    QUESTION,
    StubbedSearxng,
    log_lines,
    off_topic,
    on_topic,
    urls_of,
)
from orchestrator.tests.virtual_time import run_in_virtual_time

SEARCH = SearchRequest(query=QUESTION)
OTHER_QUERY = "outdoor unit freezing behaviour"
OTHER_SOURCES = ("mwmbl", *ENGINES)
BOTH = {"duckduckgo", BROWSER_BACKUP}
FOUND = on_topic("browser", QUESTION, 5)
RESULT_PAGE = shown(page_of(FOUND))
BEFORE_THE_BROWSER_S = STAGE_DEADLINE_S - 10
BROWSER_PAUSE_S = 30
A_LITTLE_LATER_S = 60

each_answer_without_results = pytest.mark.parametrize(
    "answer", [*FAILURES.values(), EMPTY_LIST], ids=[*FAILURES, "empty list"]
)


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    yield stub
    assert stub.violations == []


@pytest.fixture
def crawl4ai():
    return stubbed_browser_page(RESULT_PAGE)


@pytest.fixture
def start_service(searxng, crawl4ai, tmp_path):
    def start(**overrides):
        extractor = stubbed_extractor(crawl4ai)
        schedule = make_schedule(
            tmp_path / "discovery-state.sqlite3", make_sources(extra=[BROWSER_SOURCE])
        )
        return discovery_deps(
            searxng,
            schedule,
            extractor=extractor,
            discovery_backup=BrowserDiscovery(extractor),
            **overrides,
        )

    return start


@pytest.fixture
def deps(start_service):
    return start_service()


def give(searxng, **counts):
    for name, engine in searxng.engines.items():
        engine.count = counts.get(name, 0)


def browser_shows(crawl4ai, answer):
    crawl4ai.answers = {RESULT_PAGE_ADDRESS: answer}


def pages_read(crawl4ai):
    return set(crawl4ai.addresses) - {RESULT_PAGE_ADDRESS}


def found_urls(response):
    return {item.url for item in response.stats.url_diagnostics}


def contributions(response):
    return {item.engine: item.contribution_count for item in response.stats.engine_contributions}


def failed_sources(response):
    return {(item.engine, item.reason) for item in response.stats.unresponsive_engines}


async def rest_every_other_source(deps):
    await refuse(deps.source_schedule, *OTHER_SOURCES)
    await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S + 1)


async def seconds_of_rest(deps):
    ends = await deps.source_schedule.resting()
    return {name: ends_at - virtual_now() for name, ends_at in ends.items()}


async def search_by_browser_alone(deps, searxng, crawl4ai, *answers):
    searxng.is_down = True
    for answer in answers:
        browser_shows(crawl4ai, answer)
        with contextlib.suppress(SearchDependencyUnavailable):
            await run_search(SEARCH, deps)
        await asyncio.sleep(BROWSER_PAUSE_S + 1)


def test_search_with_enough_results_never_opens_the_browser(searxng, crawl4ai, deps):
    give(searxng, yahoo=5)

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    assert opened_result_pages(crawl4ai) == []
    assert contributions(response) == {"yahoo": 5}


def test_too_few_results_open_the_browser_once_with_the_question(searxng, crawl4ai, start_service):
    give(searxng, yahoo=1, seznam=2)
    deps = start_service(planner=FixedPlanner(OTHER_QUERY))

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    assert questions_of_the_browser(crawl4ai) == [QUESTION]
    assert found_urls(response) == urls_of(
        [*on_topic("yahoo", OTHER_QUERY, 1), *on_topic("seznam", QUESTION, 2), *FOUND]
    )
    assert contributions(response) == {"yahoo": 1, "seznam": 2, BROWSER_BACKUP: 5}
    assert response.stats.discovery_status == "ok"


def test_browser_is_asked_at_once_when_every_other_source_rests(searxng, crawl4ai, deps):
    async def scenario():
        await rest_every_other_source(deps)
        return asyncio.get_running_loop().time(), await run_search(SEARCH, deps)

    (searched_at, response), _ = run_in_virtual_time(scenario)

    assert searxng.requests == []
    assert crawl4ai.sent_at[RESULT_PAGE_ADDRESS] == searched_at
    assert contributions(response) == {BROWSER_BACKUP: 5}
    assert {citation.url for citation in response.citations} == urls_of(FOUND)


def test_browser_answers_at_once_when_searxng_is_stopped(searxng, crawl4ai, deps):
    searxng.is_down = True

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    assert crawl4ai.sent_at[RESULT_PAGE_ADDRESS] == 0
    assert contributions(response) == {BROWSER_BACKUP: 5}
    assert {citation.url for citation in response.citations} == urls_of(FOUND)
    assert {item.requested_url for item in response.stats.fetch_outcomes} == urls_of(FOUND)


def test_slow_first_step_leaves_the_browser_ten_seconds_and_its_results_stay(
    searxng, crawl4ai, start_service
):
    give(searxng, yahoo=2)
    searxng.engines["seznam"].seconds = searxng.engines["bing"].seconds = NEVER
    crawl4ai.seconds = {RESULT_PAGE_ADDRESS: 9}
    deps = start_service(planner=FixedPlanner(QUESTION, OTHER_QUERY))

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    assert crawl4ai.sent_at[RESULT_PAGE_ADDRESS] == pytest.approx(
        BEFORE_THE_BROWSER_S, abs=CLOCK_TOLERANCE_S
    )
    assert found_urls(response) in [
        urls_of([*on_topic("yahoo", query, 2), *FOUND]) for query in (QUESTION, OTHER_QUERY)
    ]


@each_answer_without_results
def test_browser_that_brings_nothing_leaves_the_results_of_the_steps(
    searxng, crawl4ai, deps, answer
):
    give(searxng, yahoo=2)
    browser_shows(crawl4ai, answer)

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert {citation.url for citation in response.citations} == urls_of(
        on_topic("yahoo", QUESTION, 2)
    )
    assert response.stats.discovery_status == ("ok" if answer is EMPTY_LIST else "degraded")


def test_browser_that_never_answers_ends_with_the_stage_and_rests_nobody(searxng, crawl4ai, deps):
    give(searxng, yahoo=2)
    crawl4ai.seconds = {RESULT_PAGE_ADDRESS: NEVER}

    async def scenario():
        return await run_search(SEARCH, deps), await deps.source_schedule.resting()

    (response, resting), ended_at = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert ended_at == pytest.approx(STAGE_DEADLINE_S, abs=CLOCK_TOLERANCE_S)
    assert found_urls(response) == urls_of(on_topic("yahoo", QUESTION, 2))
    assert response.stats.discovery_status == "degraded"
    assert resting == {}


@each_answer_without_results
def test_search_fails_when_searxng_is_stopped_and_the_browser_brings_nothing(
    searxng, crawl4ai, deps, answer
):
    searxng.is_down = True
    browser_shows(crawl4ai, answer)

    with pytest.raises(SearchDependencyUnavailable) as failure:
        run_in_virtual_time(run_search, SEARCH, deps)

    assert failure.value.dependency == "searxng"
    assert len(opened_result_pages(crawl4ai)) == 1


@each_answer_without_results
def test_search_without_any_source_is_empty_and_names_the_resting_ones(crawl4ai, deps, answer):
    browser_shows(crawl4ai, answer)

    async def scenario():
        await rest_every_other_source(deps)
        return await run_search(SEARCH, deps)

    response, _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert response.passages == []
    assert response.stats.discovery_status == "unavailable"
    assert response.stats.reason == "search_provider_unavailable"
    assert {item.engine for item in response.stats.resting_engines} >= set(OTHER_SOURCES)


def test_refusal_of_duckduckgo_leaves_the_browser_free_after_the_pause(searxng, crawl4ai, deps):
    give(searxng, yahoo=2)
    searxng.engines["duckduckgo"].failure = REFUSAL

    response, _ = run_in_virtual_time(run_search, SEARCH, deps)

    [asked_duckduckgo] = [item for item in searxng.requests if "duckduckgo" in item.sources]
    assert_waited(
        crawl4ai.sent_at[RESULT_PAGE_ADDRESS] - asked_duckduckgo.ended_at, PAUSE_AFTER_AN_ENGINE_S
    )
    assert contributions(response) == {"yahoo": 2, BROWSER_BACKUP: 5}
    assert {item.engine for item in response.stats.resting_engines} == {"duckduckgo"}


def test_duckduckgo_is_asked_again_only_after_the_pause_of_the_browser(searxng, crawl4ai, deps):
    del searxng.engines["duckduckgo"]
    crawl4ai.seconds = {RESULT_PAGE_ADDRESS: 4}

    async def scenario():
        await refuse(deps.source_schedule, "mwmbl", "yahoo", "seznam", "bing")
        await run_search(SEARCH, deps)
        browser_ended_at = virtual_now()
        reservation = await deps.source_schedule.reserve(["duckduckgo"], 2 * BROWSER_PAUSE_S)
        assert reservation is not None
        return virtual_now() - browser_ended_at

    waited_s, _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert_waited(waited_s, BROWSER_PAUSE_S)


@pytest.mark.parametrize(("answer", "reason"), REFUSALS.values(), ids=REFUSALS)
def test_refusal_of_the_browser_is_reported_and_rests_it_and_duckduckgo(
    searxng, crawl4ai, deps, answer, reason
):
    give(searxng, yahoo=2)
    browser_shows(crawl4ai, answer)

    async def scenario():
        refused = await run_search(SEARCH, deps)
        rests_s = await seconds_of_rest(deps)
        await asyncio.sleep(A_LITTLE_LATER_S)
        already_sent = len(searxng.requests)
        await run_search(SEARCH, deps)
        return refused, rests_s, searxng.requests[already_sent:]

    (refused, rests_s, later_requests), _ = run_in_virtual_time(scenario)

    assert failed_sources(refused) == {(BROWSER_BACKUP, reason)}
    assert {item.engine for item in refused.stats.resting_engines} == BOTH
    assert rests_s == pytest.approx(dict.fromkeys(BOTH, REST_S[0]), abs=CLOCK_TOLERANCE_S)
    assert len(opened_result_pages(crawl4ai)) == 1
    assert later_requests
    assert not any("duckduckgo" in request.sources for request in later_requests)


@pytest.mark.parametrize(("answer", "_reason"), REFUSALS.values(), ids=REFUSALS)
def test_rests_after_refusals_of_the_browser_grow_across_restarts(
    searxng, crawl4ai, start_service, answer, _reason
):
    searxng.is_down = True
    browser_shows(crawl4ai, answer)

    async def scenario():
        rests_s = []
        for _ in range(4):
            with pytest.raises(SearchDependencyUnavailable):
                await run_search(SEARCH, start_service())
            rests_s.append(await seconds_of_rest(start_service()))
            await asyncio.sleep(max(rests_s[-1].values()) + 1)
        return rests_s

    rests_s, _ = run_in_virtual_time(scenario)

    assert [set(rest_s) for rest_s in rests_s] == [BOTH] * 4
    for name in BOTH:
        assert [rest_s[name] for rest_s in rests_s] == pytest.approx(
            [*REST_S, REST_S[-1]], abs=CLOCK_TOLERANCE_S
        )


def test_refusal_of_the_browser_does_not_shorten_a_longer_rest_of_duckduckgo(
    searxng, crawl4ai, deps
):
    async def scenario():
        for rest_s in (REST_S[0], 0):
            await refuse(deps.source_schedule, "duckduckgo")
            await asyncio.sleep(rest_s + PAUSE_AFTER_AN_ENGINE_S + 1)
        before = await deps.source_schedule.resting()
        await search_by_browser_alone(
            deps, searxng, crawl4ai, REFUSALS["challenge shown as a page"][0]
        )
        return before, await deps.source_schedule.resting()

    (before, after), _ = run_in_virtual_time(scenario)

    assert set(before) == {"duckduckgo"}
    assert set(after) == BOTH
    assert after["duckduckgo"] >= before["duckduckgo"]


@pytest.mark.parametrize("answer", [RESULT_PAGE, EMPTY_LIST], ids=["results", "empty list"])
def test_answer_of_the_browser_ends_neither_the_rest_nor_the_refusals_of_duckduckgo(
    searxng, crawl4ai, deps, answer
):
    async def scenario():
        await rest_every_other_source(deps)
        before = await deps.source_schedule.resting()
        await search_by_browser_alone(deps, searxng, crawl4ai, answer)
        after = await deps.source_schedule.resting()
        await asyncio.sleep(REST_S[0])
        await refuse(deps.source_schedule, "duckduckgo")
        return before, after, await seconds_of_rest(deps)

    (before, after, next_rest_s), _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert after == before
    assert next_rest_s == pytest.approx({"duckduckgo": REST_S[1]}, abs=CLOCK_TOLERANCE_S)


@pytest.mark.parametrize("failure", OTHER_FAILURES.values(), ids=OTHER_FAILURES)
@pytest.mark.parametrize("between", [RESULT_PAGE, EMPTY_LIST], ids=["results", "empty list"])
def test_other_failures_rest_the_browser_after_the_third_in_a_row(
    searxng, crawl4ai, deps, failure, between
):
    async def scenario():
        await search_by_browser_alone(
            deps, searxng, crawl4ai, failure, failure, between, failure, failure
        )
        after_two_in_a_row = await deps.source_schedule.resting()
        await search_by_browser_alone(deps, searxng, crawl4ai, failure)
        return after_two_in_a_row, await deps.source_schedule.resting()

    (after_two_in_a_row, after_three_in_a_row), _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 6
    assert after_two_in_a_row == {}
    assert set(after_three_in_a_row) == {BROWSER_BACKUP}


def test_timeouts_of_the_browser_rest_nobody(searxng, crawl4ai, deps):
    async def scenario():
        await search_by_browser_alone(deps, searxng, crawl4ai, *[TIMED_OUT] * 4)
        return await deps.source_schedule.resting()

    resting, _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 4
    assert resting == {}


HOSTS = {f"browser-{index}.test" for index in range(5)}
FIRST_HOST = {"browser-0.test"}


@pytest.mark.parametrize(
    ("request_fields", "overrides", "readable"),
    [
        ({}, {}, HOSTS),
        ({}, {"blocklist": FIRST_HOST}, HOSTS - FIRST_HOST),
        ({}, {"domain_allowlist": FIRST_HOST, "allowlist_only": True}, FIRST_HOST),
        ({}, {"url_safety": lambda results: results[1:]}, HOSTS - FIRST_HOST),
        ({"exclude_domains": sorted(FIRST_HOST)}, {}, HOSTS - FIRST_HOST),
        ({"domains": sorted(FIRST_HOST)}, {}, FIRST_HOST),
    ],
    ids=["no limit", "blocklist", "allowlist", "URL check", "excluded domains", "domains"],
)
def test_results_of_the_browser_pass_the_checks_of_all_results(
    searxng, crawl4ai, start_service, request_fields, overrides, readable
):
    searxng.is_down = True
    request = SearchRequest(query=QUESTION, **request_fields)

    run_in_virtual_time(run_search, request, start_service(**overrides))

    assert pages_read(crawl4ai) == {
        result["url"] for result in FOUND if any(host in result["url"] for host in readable)
    }


def test_off_topic_answer_of_the_browser_is_dropped_beside_the_other_results(
    searxng, crawl4ai, deps
):
    give(searxng, yahoo=2)
    browser_shows(crawl4ai, shown(page_of(off_topic("browser", 10))))

    async def scenario():
        return await run_search(SEARCH, deps), await deps.source_schedule.resting()

    (response, resting), _ = run_in_virtual_time(scenario)

    assert found_urls(response) == urls_of(on_topic("yahoo", QUESTION, 2))
    assert failed_sources(response) == {(BROWSER_BACKUP, "off_topic")}
    assert resting == {}


def test_off_topic_answer_of_the_browser_stays_when_no_other_source_was_asked(crawl4ai, deps):
    unrelated = off_topic("browser", 10)
    browser_shows(crawl4ai, shown(page_of(unrelated)))

    async def scenario():
        await rest_every_other_source(deps)
        return await run_search(SEARCH, deps)

    response, _ = run_in_virtual_time(scenario)

    assert found_urls(response) == urls_of(unrelated)
    assert failed_sources(response) == set()


def test_request_of_the_browser_writes_its_log_line(searxng, crawl4ai, deps, caplog):
    caplog.set_level(logging.INFO)
    searxng.is_down = True
    crawl4ai.seconds = {RESULT_PAGE_ADDRESS: 4}

    run_in_virtual_time(run_search, SEARCH, deps)

    [line] = log_lines(caplog.records, "discovery_request")
    assert (line["sources"], line["query_hash"]) == ([BROWSER_BACKUP], query_hash(QUESTION))
    assert line["elapsed_ms"] == pytest.approx(4000, abs=5)


def test_two_searches_at_the_same_moment_open_the_browser_once(searxng, crawl4ai, deps):
    crawl4ai.seconds = {RESULT_PAGE_ADDRESS: 4}

    async def scenario():
        await rest_every_other_source(deps)
        return await asyncio.gather(*(run_search(SEARCH, deps) for _ in range(2)))

    responses, _ = run_in_virtual_time(scenario)

    assert len(opened_result_pages(crawl4ai)) == 1
    assert sorted(len(response.citations) for response in responses) == [0, 5]


@pytest.mark.parametrize(
    ("searxng_is_down", "resting"),
    [(False, ()), (True, ()), (False, OTHER_SOURCES)],
    ids=["nothing found", "SearXNG is stopped", "every other source rests"],
)
def test_site_map_never_opens_the_browser(searxng, crawl4ai, deps, searxng_is_down, resting):
    give(searxng)
    searxng.is_down = searxng_is_down
    request = MapRequest(
        url="https://a.test/start", sitemap="skip", include_search=True, max_pages=1
    )

    async def scenario():
        await refuse(deps.source_schedule, *resting)
        await run_map(request, deps)

    run_in_virtual_time(scenario)

    assert "https://a.test/start" in crawl4ai.addresses
    assert opened_result_pages(crawl4ai) == []
