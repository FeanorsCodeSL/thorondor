import pytest

from orchestrator.models import MapRequest, SearchRequest
from orchestrator.pipeline import run_search
from orchestrator.site_pipeline import run_map
from orchestrator.tests.discovery_stub import (
    ENGINES,
    REFUSAL,
    discovery_deps,
    make_schedule,
    refuse,
)
from orchestrator.tests.searxng_stub import (
    QUESTION,
    StubbedSearxng,
    assert_paced,
    urls_of,
    web_result,
)
from orchestrator.tests.virtual_time import run_in_virtual_time

MAP = MapRequest(url="https://a.io/start", sitemap="skip", include_search=True, max_pages=1)
SEARCH_PART_IS_MISSING = {"search_augmentation_failed", "search_augmentation_degraded"}


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    for name, engine in stub.engines.items():
        engine.results = [web_result(f"https://a.io/{name}", "Page of the site")]
    yield stub
    assert stub.violations == []


@pytest.fixture
def schedule(tmp_path):
    return make_schedule(tmp_path / "discovery-state.sqlite3")


@pytest.fixture
def deps(searxng, schedule):
    return discovery_deps(searxng, schedule)


def found_by_search(response):
    return {record.url for record in response.urls if "search" in record.sources}


def test_site_search_asks_the_free_sources_once_although_they_find_little(searxng, deps):
    response, _ = run_in_virtual_time(run_map, MAP, deps)

    assert [(request.query, set(request.sources)) for request in searxng.requests] == [
        ("site:a.io", {"mwmbl", "duckduckgo", "yahoo"})
    ]
    assert found_by_search(response) == {
        "https://a.io/mwmbl",
        "https://a.io/duckduckgo",
        "https://a.io/yahoo",
    }
    assert not SEARCH_PART_IS_MISSING & set(response.warnings)


def test_site_search_keeps_the_urls_of_a_source_that_names_no_word_of_its_query(searxng, deps):
    unnamed = [web_result(f"https://a.io/{index}", "Guide") for index in range(6)]
    named = [web_result(f"https://a.io/named/{index}", "Page of the site") for index in range(6)]
    searxng.engines["duckduckgo"].results = unnamed
    searxng.engines["yahoo"].results = named

    response, _ = run_in_virtual_time(run_map, MAP, deps)

    assert found_by_search(response) >= urls_of(unnamed)
    assert not SEARCH_PART_IS_MISSING & set(response.warnings)


def test_site_search_keeps_the_pauses_of_the_searches(searxng, deps):
    async def scenario():
        await run_search(SearchRequest(query=QUESTION), deps)
        already_sent = len(searxng.requests)
        await run_map(MAP, deps)
        return already_sent

    already_sent, _ = run_in_virtual_time(scenario)

    assert len(searxng.requests) == already_sent + 1
    assert_paced(searxng.requests, {"mwmbl": 1, **dict.fromkeys(ENGINES, 10)})


def test_refusal_of_a_site_search_is_a_warning_and_starts_a_rest(searxng, schedule, deps):
    searxng.engines["yahoo"].failure = REFUSAL

    async def scenario():
        return await run_map(MAP, deps), await schedule.resting()

    (response, resting), _ = run_in_virtual_time(scenario)

    assert "search_augmentation_degraded" in response.warnings
    assert "https://a.io/duckduckgo" in found_by_search(response)
    assert set(resting) == {"yahoo"}


def test_resting_source_that_a_site_search_did_not_ask_is_no_warning(searxng, schedule, deps):
    async def scenario():
        await refuse(schedule, "duckduckgo")
        return await run_map(MAP, deps)

    response, _ = run_in_virtual_time(scenario)

    assert [set(request.sources) for request in searxng.requests] == [{"mwmbl", "yahoo", "seznam"}]
    assert not SEARCH_PART_IS_MISSING & set(response.warnings)


def test_map_without_a_free_source_continues_with_a_warning(searxng, schedule, deps):
    async def scenario():
        await refuse(schedule, "mwmbl", *ENGINES)
        return await run_map(MAP, deps)

    response, elapsed_s = run_in_virtual_time(scenario)

    assert searxng.requests == []
    assert SEARCH_PART_IS_MISSING & set(response.warnings)
    assert [record.url for record in response.urls] == ["https://a.io/start"]
    assert elapsed_s == 0
