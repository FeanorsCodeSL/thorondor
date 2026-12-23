import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass, field

import anyio
import httpx
import pytest

from orchestrator import fakes
from orchestrator.discovery_stage import discover
from orchestrator.models import SearchRequest, SearchStats
from orchestrator.observability import query_hash
from orchestrator.pipeline import SearchDependencyUnavailable, run_search
from orchestrator.resource_policy import ResourcePolicy
from orchestrator.source_schedule import Source, SourceSchedule
from orchestrator.tests.discovery_stub import (
    BACKUP_SOURCE,
    BROWSER,
    ENGINES,
    EPOCH,
    PAUSE_AFTER_AN_ENGINE_S,
    REFUSAL,
    RESERVATION_S,
    REST_S,
    STAGE_DEADLINE_S,
    WAKE_UP_TOLERANCE_S,
    assert_waited,
    discovery_deps,
    make_schedule,
    make_sources,
    refuse,
)
from orchestrator.tests.searxng_stub import (
    CLOCK_TOLERANCE_S,
    NEVER,
    QUESTION,
    StubbedEngine,
    StubbedSearxng,
    assert_paced,
    log_lines,
    off_topic,
    on_topic,
    urls_of,
    web_result,
)
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import DiscoveryContribution, DiscoveryOutcome, DiscoveryResult

SUBQUERIES = (
    "heat pump defrost cycle",
    "heat pump seasonal efficiency",
    "cold climate refrigerant",
)
OTHER_QUERY = "outdoor unit freezing behaviour"
BEFORE_THE_BACKUP_S = STAGE_DEADLINE_S - 10
PAUSES_S = {"mwmbl": 1, **dict.fromkeys(ENGINES, PAUSE_AFTER_AN_ENGINE_S)}
TOPIC_SOURCES = {"stackoverflow", "github", "mdn", "arxiv", "wikipedia"}


@dataclass
class StubbedBackup:
    count: int = 5
    seconds: float = 2.0
    error: Exception | None = None
    source: str = BACKUP_SOURCE.name
    queries: list[tuple[str, str | None]] = field(default_factory=list)
    asked_at: list[float] = field(default_factory=list)

    async def search(self, query: str, freshness: str | None = None) -> DiscoveryOutcome:
        self.queries.append((query, freshness))
        self.asked_at.append(time.monotonic())
        await (asyncio.Event().wait() if self.seconds == NEVER else asyncio.sleep(self.seconds))
        if self.error is not None:
            raise self.error
        return DiscoveryOutcome(
            [
                DiscoveryResult(
                    result["title"],
                    result["url"],
                    result["content"],
                    self.source,
                    1 / position,
                    contributions=(
                        DiscoveryContribution(query, self.source, position, 1 / position),
                    ),
                )
                for position, result in enumerate(on_topic(self.source, query, self.count), start=1)
            ],
            [],
        )

    def urls(self, query: str = QUESTION) -> set[str]:
        return urls_of(on_topic(self.source, query, self.count))


@dataclass(frozen=True)
class Discovered:
    urls: set[str]
    stats: SearchStats

    @property
    def unresponsive(self) -> set[tuple[str, str]]:
        return {(item.engine, item.reason) for item in self.stats.unresponsive_engines}

    @property
    def contributions(self) -> dict[str, int]:
        return {item.engine: item.contribution_count for item in self.stats.engine_contributions}


async def discover_urls(
    deps,
    *subqueries: str,
    query: str = QUESTION,
    max_urls: int = 6,
    topic: str = "general",
    backup: StubbedBackup | None = None,
    **request_fields: object,
) -> Discovered:
    stats = SearchStats()
    results = await discover(
        SearchRequest(query=query, **request_fields),
        deps,
        stats,
        list(subqueries) or [query],
        max_urls,
        topic=topic,
        backup=backup,
    )
    return Discovered({result.url for result in results}, stats)


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    yield stub
    assert stub.violations == []


@pytest.fixture
def state_path(tmp_path):
    return tmp_path / "discovery-state.sqlite3"


@pytest.fixture
def schedule(state_path):
    return make_schedule(state_path, make_sources(extra=[BACKUP_SOURCE]))


@pytest.fixture
def deps(searxng, schedule):
    return discovery_deps(searxng, schedule)


def give_few_results(searxng, *names, count=1):
    for name in names:
        searxng.engines[name].count = count


def found(searxng, name, query=QUESTION):
    return urls_of(on_topic(name, query, searxng.engines[name].count))


def test_subqueries_at_the_same_moment_ask_different_engines_at_once(searxng, deps):
    discovered, _ = run_in_virtual_time(discover_urls, deps, *SUBQUERIES[:2])

    assert [request.started_at for request in searxng.requests] == [0, 0]
    assert {request.query for request in searxng.requests} == set(SUBQUERIES[:2])
    first, second = searxng.asked_sources()
    assert len(first - {"mwmbl"}) == len(second - {"mwmbl"}) == 2
    assert (first | second) - {"mwmbl"} == set(ENGINES)
    assert ("mwmbl" in first) != ("mwmbl" in second)
    assert discovered.stats.discovery_status == "ok"


def test_third_subquery_waits_for_the_first_engine_that_becomes_free(searxng, deps):
    discovered, _ = run_in_virtual_time(discover_urls, deps, *SUBQUERIES)

    assert len(searxng.requests) == 3
    last = searxng.requests[-1]
    assert "mwmbl" in last.sources
    assert set(last.sources) & set(ENGINES)
    assert_waited(last.started_at, PAUSE_AFTER_AN_ENGINE_S + 1)
    assert_paced(searxng.requests, PAUSES_S)
    assert [item.status for item in discovered.stats.subquery_diagnostics] == ["ok"] * 3
    assert discovered.stats.discovery_status == "ok"


def test_searches_at_the_same_moment_never_share_a_source_and_keep_its_pause(searxng, deps):
    async def scenario():
        return await asyncio.gather(
            *(run_search(SearchRequest(query=QUESTION), deps) for _ in range(4))
        )

    responses, _ = run_in_virtual_time(scenario)

    assert len(searxng.requests) == 4
    assert_paced(searxng.requests, PAUSES_S)
    assert all(response.passages for response in responses)


def test_two_services_on_one_state_never_share_a_source_and_keep_its_pause(searxng, state_path):
    services = [
        discovery_deps(searxng, make_schedule(state_path))
        for _ in range(2)
    ]

    async def scenario():
        await asyncio.gather(
            *(
                run_search(SearchRequest(query=QUESTION), deps)
                for deps in services
                for _ in range(2)
            )
        )

    run_in_virtual_time(scenario)

    assert len(searxng.requests) == 4
    assert_paced(searxng.requests, PAUSES_S)


def test_searches_one_after_another_rotate_the_engines(searxng, deps):
    async def scenario():
        for _ in range(3):
            await run_search(SearchRequest(query=QUESTION), deps)
            await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S)

    run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [
        {"mwmbl", "duckduckgo", "yahoo"},
        {"mwmbl", "seznam", "bing"},
        {"mwmbl", "duckduckgo", "yahoo"},
    ]


def test_each_of_three_searches_in_a_row_asks_an_engine(searxng, deps):
    async def scenario():
        for _ in range(3):
            await run_search(SearchRequest(query=QUESTION), deps)

    run_in_virtual_time(scenario)

    assert [bool(asked & set(ENGINES)) for asked in searxng.asked_sources()] == [True] * 3
    assert_paced(searxng.requests, PAUSES_S)


def test_search_while_every_engine_rests_asks_the_program_interface_at_once(
    searxng, schedule, deps
):
    async def scenario():
        await refuse(schedule, *ENGINES)
        return await run_search(SearchRequest(query=QUESTION), deps)

    response, _ = run_in_virtual_time(scenario)

    assert [request.sources for request in searxng.requests] == [("mwmbl",)]
    assert_waited(searxng.requests[0].started_at, 0)
    assert response.passages


def test_every_program_interface_is_asked_for_every_subquery(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(open_sources=("mwmbl", "keenable")))
    deps = discovery_deps(searxng, schedule)

    async def scenario():
        for subquery in SUBQUERIES:
            await discover_urls(deps, subquery)
            await asyncio.sleep(2)

    run_in_virtual_time(scenario)

    assert [{"mwmbl", "keenable"} <= asked for asked in searxng.asked_sources()] == [True] * 3


@pytest.mark.parametrize(
    ("topic", "topic_sources"),
    [
        ("general", set()),
        ("code", {"stackoverflow", "github", "mdn"}),
        ("science", {"arxiv", "wikipedia"}),
    ],
)
def test_topic_adds_its_own_sources(searxng, deps, topic, topic_sources):
    async def scenario():
        return await discover_urls(deps, topic=topic)

    run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"mwmbl", "duckduckgo", "yahoo"} | topic_sources]


def test_topic_sources_are_not_asked_again_for_too_few_urls(searxng, deps):
    for engine in searxng.engines.values():
        engine.count = 0

    async def scenario():
        return await discover_urls(deps, topic="code")

    run_in_virtual_time(scenario)

    assert searxng.asked_sources()[1] == {"seznam", "bing"}


def test_search_without_a_topic_asks_no_topic_source(searxng, deps):
    give_few_results(searxng, *searxng.engines)

    run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert len(searxng.requests) == 2
    assert not set.union(*searxng.asked_sources()) & TOPIC_SOURCES


def test_too_few_urls_send_the_question_to_the_two_next_engines(searxng, deps):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    backup = StubbedBackup()

    async def scenario():
        return await discover_urls(deps, OTHER_QUERY, backup=backup)

    discovered, ended_at = run_in_virtual_time(scenario)

    assert [(request.query, set(request.sources)) for request in searxng.requests] == [
        (OTHER_QUERY, {"mwmbl", "duckduckgo", "yahoo"}),
        (QUESTION, {"seznam", "bing"}),
    ]
    assert discovered.urls == {
        *found(searxng, "mwmbl", OTHER_QUERY),
        *found(searxng, "duckduckgo", OTHER_QUERY),
        *found(searxng, "yahoo", OTHER_QUERY),
        *found(searxng, "seznam"),
        *found(searxng, "bing"),
    }
    assert backup.queries == []
    assert ended_at == pytest.approx(2, abs=CLOCK_TOLERANCE_S)


def test_second_step_waits_for_a_free_engine_and_asks_no_other_source(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(("duckduckgo", "yahoo")))
    deps = discovery_deps(searxng, schedule)
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")

    async def scenario():
        await discover_urls(deps, OTHER_QUERY)

    run_in_virtual_time(scenario)

    second = searxng.requests[1]
    assert (second.query, set(second.sources)) == (QUESTION, {"duckduckgo", "yahoo"})
    assert_waited(second.started_at, 1 + PAUSE_AFTER_AN_ENGINE_S)


def test_engine_that_got_exactly_the_question_is_not_asked_it_again(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(("duckduckgo", "yahoo")))
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")

    async def scenario():
        return await discover_urls(discovery_deps(searxng, schedule))

    discovered, ended_at = run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"mwmbl", "duckduckgo", "yahoo"}]
    assert ended_at == pytest.approx(1, abs=CLOCK_TOLERANCE_S)
    assert discovered.stats.discovery_status == "ok"
    assert [item.status for item in discovered.stats.subquery_diagnostics] == ["ok"]


def test_later_steps_follow_the_subqueries_in_the_diagnostics(searxng, deps):
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["seznam"].count = 2

    async def scenario():
        return await discover_urls(
            deps, OTHER_QUERY, backup=StubbedBackup(error=RuntimeError("browser crashed"))
        )

    discovered, _ = run_in_virtual_time(scenario)

    assert [
        (item.query, item.status, item.result_count, item.failure_reason)
        for item in discovered.stats.subquery_diagnostics
    ] == [
        (OTHER_QUERY, "ok", 0, None),
        (QUESTION, "ok", 2, None),
        (QUESTION, "failed", 0, "unavailable"),
    ]
    assert discovered.stats.discovery_status == "degraded"


@pytest.mark.parametrize(
    ("found_urls", "max_urls", "requests"),
    [(5, None, 1), (4, None, 2), (5, 20, 1), (3, 3, 1), (2, 3, 2), (1, 1, 1), (0, 1, 2)],
)
def test_five_urls_or_the_wanted_number_are_enough(searxng, deps, found_urls, max_urls, requests):
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["yahoo"].count = found_urls

    run_in_virtual_time(run_search, SearchRequest(query=QUESTION, max_urls=max_urls), deps)

    assert len(searxng.requests) == requests


FIRST_TWO_HOSTS = {"yahoo-0.test", "yahoo-1.test"}
LAST_FOUR_HOSTS = {f"yahoo-{index}.test" for index in range(2, 6)}


@pytest.mark.parametrize(
    ("request_fields", "overrides", "requests"),
    [
        ({}, {}, 1),
        ({"exclude_domains": sorted(FIRST_TWO_HOSTS)}, {}, 2),
        ({"domains": sorted(LAST_FOUR_HOSTS)}, {}, 2),
        ({}, {"blocklist": FIRST_TWO_HOSTS}, 2),
        ({}, {"domain_allowlist": LAST_FOUR_HOSTS, "allowlist_only": True}, 2),
        ({}, {"url_safety": lambda results: results[2:]}, 2),
    ],
    ids=[
        "nothing refused",
        "excluded domains",
        "domains",
        "blocklist",
        "allowlist",
        "URL check",
    ],
)
def test_only_urls_that_may_be_read_count(searxng, schedule, request_fields, overrides, requests):
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["yahoo"].count = 6
    deps = discovery_deps(searxng, schedule, **overrides)

    run_in_virtual_time(run_search, SearchRequest(query=QUESTION, **request_fields), deps)

    assert len(searxng.requests) == requests


def test_copies_of_one_url_count_once(searxng, deps):
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["yahoo"].results = [
        web_result(url, QUESTION)
        for url in (
            "https://a.test/page",
            "https://a.test/page/",
            "https://a.test/page?utm_source=x",
            "https://b.test/page",
            "https://c.test/page",
            "https://d.test/page",
        )
    ]

    run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert len(searxng.requests) == 2


@pytest.mark.parametrize("freshness", [None, "week"])
def test_backup_gets_the_question_and_its_freshness(searxng, deps, freshness):
    give_few_results(searxng, *searxng.engines, count=0)
    backup = StubbedBackup()

    async def scenario():
        await discover_urls(deps, OTHER_QUERY, backup=backup, freshness=freshness)

    run_in_virtual_time(scenario)

    assert backup.queries == [(QUESTION, freshness)]


def test_backup_is_asked_once_when_both_steps_find_too_few(searxng, deps):
    give_few_results(searxng, "yahoo")
    give_few_results(searxng, "mwmbl", "duckduckgo", "seznam", "bing", count=0)
    backup = StubbedBackup(count=1)

    async def scenario():
        return await discover_urls(deps, OTHER_QUERY, backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    assert len(searxng.requests) == 2
    assert len(backup.queries) == 1
    assert discovered.urls == found(searxng, "yahoo", OTHER_QUERY) | backup.urls()
    assert discovered.contributions == {"yahoo": 1, BACKUP_SOURCE.name: 1}


@pytest.mark.parametrize(
    ("backup", "ended_at", "backup_asked_at"),
    [
        (None, STAGE_DEADLINE_S, []),
        (StubbedBackup(seconds=9), BEFORE_THE_BACKUP_S + 9, [BEFORE_THE_BACKUP_S]),
    ],
    ids=["without a backup", "with a backup"],
)
def test_slow_first_step_ends_in_time_and_keeps_the_finished_results(
    searxng, deps, backup, ended_at, backup_asked_at
):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    searxng.engines["seznam"].seconds = searxng.engines["bing"].seconds = NEVER

    async def scenario():
        return await discover_urls(deps, *SUBQUERIES[:2], backup=backup)

    discovered, stage_ended_at = run_in_virtual_time(scenario)

    finished = next(request for request in searxng.requests if "duckduckgo" in request.sources)
    from_the_first_step = set().union(
        *(found(searxng, name, finished.query) for name in finished.sources)
    )
    assert len(searxng.requests) == 2
    assert discovered.urls == from_the_first_step | (backup.urls() if backup else set())
    assert (backup.asked_at if backup else []) == pytest.approx(
        backup_asked_at, abs=CLOCK_TOLERANCE_S
    )
    assert stage_ended_at == pytest.approx(ended_at, abs=CLOCK_TOLERANCE_S)


def test_subquery_that_never_gets_a_source_costs_only_itself(searxng, state_path):
    sources = make_sources(("yahoo",), (), engine_pause_s=60)
    deps = discovery_deps(searxng, make_schedule(state_path, sources))

    async def scenario():
        return await discover_urls(deps, *SUBQUERIES[:2])

    discovered, _ = run_in_virtual_time(scenario)

    [answered] = searxng.requests
    assert discovered.urls == found(searxng, "yahoo", answered.query)
    assert {
        (item.query == answered.query, item.status, item.failure_reason)
        for item in discovered.stats.subquery_diagnostics
    } == {(True, "ok", None), (False, "failed", "search_provider_unavailable")}
    assert discovered.stats.discovery_status == "degraded"


@pytest.mark.parametrize(
    ("backup", "ended_at"),
    [(None, STAGE_DEADLINE_S), (StubbedBackup(), BEFORE_THE_BACKUP_S + 2)],
    ids=["without a backup", "with a backup"],
)
def test_slow_second_step_ends_in_time_and_keeps_the_first_results(searxng, deps, backup, ended_at):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    searxng.engines["seznam"].seconds = NEVER

    async def scenario():
        return await discover_urls(deps, backup=backup)

    discovered, stage_ended_at = run_in_virtual_time(scenario)

    assert searxng.asked_sources()[1] == {"seznam", "bing"}
    assert discovered.urls == {
        *found(searxng, "mwmbl"),
        *found(searxng, "duckduckgo"),
        *found(searxng, "yahoo"),
        *(backup.urls() if backup else ()),
    }
    assert stage_ended_at == pytest.approx(ended_at, abs=CLOCK_TOLERANCE_S)


def test_address_that_cannot_be_read_costs_only_itself(searxng, deps):
    readable = on_topic("yahoo", QUESTION, 5)
    searxng.engines["yahoo"].results = [web_result("https://[half/page", QUESTION), *readable]

    async def scenario():
        return await discover_urls(deps)

    discovered, _ = run_in_virtual_time(scenario)

    assert discovered.urls == {
        *found(searxng, "mwmbl"),
        *found(searxng, "duckduckgo"),
        *urls_of(readable),
    }


def test_failed_second_step_keeps_the_first_results(searxng, deps):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    searxng.refused_queries = {QUESTION}

    async def scenario():
        return await discover_urls(deps, OTHER_QUERY)

    discovered, _ = run_in_virtual_time(scenario)

    assert searxng.requests[1].query == QUESTION
    assert discovered.urls == {
        *found(searxng, "mwmbl", OTHER_QUERY),
        *found(searxng, "duckduckgo", OTHER_QUERY),
        *found(searxng, "yahoo", OTHER_QUERY),
    }


@pytest.mark.parametrize(
    ("backup", "ended_at"),
    [
        (StubbedBackup(seconds=NEVER), STAGE_DEADLINE_S),
        (StubbedBackup(error=RuntimeError("browser crashed")), 4),
    ],
    ids=["slow", "failed"],
)
def test_backup_without_an_answer_keeps_the_results_of_the_steps(searxng, deps, backup, ended_at):
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["yahoo"].count = 2

    async def scenario():
        return await discover_urls(deps, backup=backup)

    discovered, stage_ended_at = run_in_virtual_time(scenario)

    assert len(backup.queries) == 1
    assert discovered.urls == found(searxng, "yahoo")
    assert stage_ended_at == pytest.approx(ended_at, abs=CLOCK_TOLERANCE_S)


def test_backup_is_asked_at_once_when_every_other_source_rests(searxng, schedule, deps):
    backup = StubbedBackup()

    async def scenario():
        await refuse(schedule, "mwmbl", *ENGINES)
        return await discover_urls(deps, backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    assert searxng.requests == []
    assert backup.asked_at == [0]
    assert discovered.urls == backup.urls()
    assert set(discovered.contributions) == {BACKUP_SOURCE.name}


def test_backup_is_asked_at_once_when_every_pause_outlasts_the_steps(searxng, state_path):
    sources = make_sources(("yahoo",), (), [BACKUP_SOURCE], engine_pause_s=25)
    deps = discovery_deps(searxng, make_schedule(state_path, sources))
    backup = StubbedBackup()

    async def scenario():
        await discover_urls(deps)
        started_at = time.monotonic()
        await discover_urls(deps, backup=backup)
        return started_at

    started_at, _ = run_in_virtual_time(scenario)

    assert len(searxng.requests) == 1
    assert backup.asked_at == [started_at]


def test_resting_backup_is_not_asked_and_leaves_its_time_to_the_steps(searxng, schedule, deps):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    searxng.engines["seznam"].seconds = NEVER
    backup = StubbedBackup()

    async def scenario():
        await refuse(schedule, BACKUP_SOURCE.name)
        return await discover_urls(deps, backup=backup)

    _, stage_ended_at = run_in_virtual_time(scenario)

    assert backup.queries == []
    assert stage_ended_at == pytest.approx(STAGE_DEADLINE_S, abs=CLOCK_TOLERANCE_S)


@pytest.mark.parametrize(
    ("deadline_s", "steps_end_at"), [(60, 50), (30, 20), (24, 16), (6, 4)]
)
def test_steps_leave_the_backup_ten_seconds_or_a_third_of_a_shorter_deadline(
    searxng, schedule, deadline_s, steps_end_at
):
    for engine in searxng.engines.values():
        engine.seconds = NEVER
    policy = ResourcePolicy(discovery_stage_deadline_s=deadline_s)
    deps = discovery_deps(searxng, schedule, resource_policy=policy)
    backup = StubbedBackup(seconds=1)

    async def scenario():
        return await discover_urls(deps, backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    assert backup.asked_at == pytest.approx([steps_end_at], abs=CLOCK_TOLERANCE_S)
    assert discovered.urls == backup.urls()


@pytest.mark.parametrize(
    ("backup", "backup_rests", "second_step"),
    [
        (StubbedBackup(source=BROWSER.name), False, {"yahoo", "seznam"}),
        (StubbedBackup(source=BROWSER.name), True, {"duckduckgo"}),
        (None, False, {"duckduckgo"}),
    ],
    ids=["free", "resting", "off"],
)
def test_second_step_leaves_duckduckgo_to_the_backup_that_can_be_asked(
    searxng, state_path, backup, backup_rests, second_step
):
    engines = ("yahoo", "seznam", "duckduckgo")
    give_few_results(searxng, *searxng.engines, count=0)
    schedule = make_schedule(state_path, make_sources(engines, extra=[BROWSER]))
    same_state_without_a_provider = make_schedule(
        state_path, [Source(BROWSER.name, "open", pause_s=0)]
    )

    async def scenario():
        if backup_rests:
            await refuse(same_state_without_a_provider, BROWSER.name)
        await discover_urls(discovery_deps(searxng, schedule), OTHER_QUERY, backup=backup)

    run_in_virtual_time(scenario)

    assert [(request.query, set(request.sources)) for request in searxng.requests] == [
        (OTHER_QUERY, {"mwmbl", "yahoo", "seznam"}),
        (QUESTION, second_step),
    ]


def test_backup_follows_the_first_step_when_its_provider_is_the_only_engine(searxng, state_path):
    sources = make_sources(("duckduckgo",), extra=[BROWSER])
    deps = discovery_deps(searxng, make_schedule(state_path, sources))
    give_few_results(searxng, "mwmbl", "duckduckgo")
    backup = StubbedBackup(source=BROWSER.name)

    async def scenario():
        return await discover_urls(deps, OTHER_QUERY, backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    assert [request.query for request in searxng.requests] == [OTHER_QUERY]
    assert backup.queries == [(QUESTION, None)]
    assert discovered.urls == backup.urls() | {
        *found(searxng, "mwmbl", OTHER_QUERY),
        *found(searxng, "duckduckgo", OTHER_QUERY),
    }


def test_backup_keeps_the_pause_of_the_provider_that_it_shares(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(extra=[BROWSER]))
    give_few_results(searxng, *searxng.engines, count=0)
    backup = StubbedBackup(source=BROWSER.name)

    async def scenario():
        return await discover_urls(discovery_deps(searxng, schedule), backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    asked_duckduckgo = next(
        request for request in searxng.requests if "duckduckgo" in request.sources
    )
    [asked_at] = backup.asked_at
    assert_waited(asked_at - asked_duckduckgo.ended_at, PAUSE_AFTER_AN_ENGINE_S)
    assert discovered.urls == backup.urls()


def test_backup_answers_when_searxng_is_down(searxng, deps):
    searxng.is_down = True
    backup = StubbedBackup()

    async def scenario():
        return await discover_urls(deps, backup=backup)

    discovered, _ = run_in_virtual_time(scenario)

    assert discovered.urls == backup.urls()
    assert backup.asked_at == pytest.approx([0], abs=WAKE_UP_TOLERANCE_S)


def test_discovery_fails_when_searxng_is_down_and_the_backup_finds_nothing(searxng, deps):
    searxng.is_down = True

    async def scenario():
        return await discover_urls(deps, backup=StubbedBackup(count=0))

    with pytest.raises(SearchDependencyUnavailable) as failure:
        run_in_virtual_time(scenario)

    assert (failure.value.dependency, failure.value.reason) == (
        "searxng",
        "searxng_unavailable",
    )


def test_malformed_subquery_response_is_isolated_from_healthy_sibling(searxng, deps):
    searxng.malformed_queries = {SUBQUERIES[1]}

    discovered, _ = run_in_virtual_time(discover_urls, deps, *SUBQUERIES[:2])

    assert discovered.urls
    assert discovered.stats.discovery_status == "degraded"
    assert [
        (item.query, item.status, item.failure_reason)
        for item in discovered.stats.subquery_diagnostics
    ] == [(SUBQUERIES[0], "ok", None), (SUBQUERIES[1], "failed", "malformed_response")]


def test_config_is_read_before_every_search_request_when_caching_is_disabled(
    searxng, schedule
):
    from orchestrator.tests.searxng_stub import searxng_discovery

    deps = discovery_deps(
        searxng,
        schedule,
        discovery=searxng_discovery(searxng, config_cache_ttl_s=0.0),
    )

    async def scenario():
        for _ in range(3):
            await run_search(SearchRequest(query=QUESTION), deps)

    run_in_virtual_time(scenario)

    searches = [index for index, path in enumerate(searxng.paths) if path == "/search"]
    assert len(searches) == 3
    assert [searxng.paths[index - 1] for index in searches] == ["/config"] * 3


def test_config_cache_hit_counts_for_immediate_expired_waited_and_zero_ttl(
    searxng, state_path
):
    from orchestrator.tests.searxng_stub import searxng_discovery

    schedule = make_schedule(state_path, make_sources(ENGINES, ()))
    deps = discovery_deps(
        searxng,
        schedule,
        discovery=searxng_discovery(searxng, config_cache_ttl_s=5.0),
    )

    async def immediate_and_expired():
        await discover_urls(deps)
        await discover_urls(deps)
        count_after_immediate_pair = searxng.paths.count("/config")
        await asyncio.sleep(6.0)
        await discover_urls(deps)
        count_after_expiry_and_wait = searxng.paths.count("/config")
        return count_after_immediate_pair, count_after_expiry_and_wait

    (after_pair, after_expiry_and_wait), _ = run_in_virtual_time(immediate_and_expired)

    assert after_pair == 1
    assert after_expiry_and_wait == 3


def test_config_cache_hit_count_with_ttl_zero_skips_duplicate_post_reserve_call_when_immediate(
    searxng, state_path
):
    from orchestrator.tests.searxng_stub import searxng_discovery

    schedule = make_schedule(state_path, make_sources(ENGINES, ()))
    deps = discovery_deps(
        searxng,
        schedule,
        discovery=searxng_discovery(searxng, config_cache_ttl_s=0.0),
    )

    async def scenario():
        await discover_urls(deps)
        await discover_urls(deps)

    run_in_virtual_time(scenario)

    assert searxng.paths == ["/config", "/search", "/config", "/search"]


def test_engine_disappearing_during_wait_shorter_than_cache_ttl_is_never_queried_and_refunds_allowance(
    searxng, state_path
):
    from orchestrator.source_schedule import Allowance
    from orchestrator.tests.searxng_stub import searxng_discovery

    sources = (
        Source("mwmbl", "open", pause_s=1, allowance=Allowance(2, 100)),
        Source("keenable", "open", pause_s=1),
    )
    schedule = make_schedule(state_path, sources)
    deps = discovery_deps(
        searxng,
        schedule,
        discovery=searxng_discovery(searxng, config_cache_ttl_s=5.0),
    )

    async def scenario():
        await discover_urls(deps)
        waiting = asyncio.create_task(discover_urls(deps))
        await asyncio.sleep(0.5)
        del searxng.engines["mwmbl"]
        await waiting
        await asyncio.sleep(2.0)
        second_use = await schedule.reserve(["mwmbl"], 0)
        assert second_use is not None
        await schedule.release(second_use, [])
        await asyncio.sleep(2.0)
        third_use = await schedule.reserve(["mwmbl"], 0)
        return third_use

    third_use, _ = run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"mwmbl", "keenable"}, {"keenable"}]
    assert searxng.paths.count("/config") == 2
    assert third_use is None


def test_source_that_config_does_not_list_leaves_its_place_to_the_next_engine(
    searxng, deps, caplog
):
    caplog.set_level(logging.INFO)
    del searxng.engines["duckduckgo"], searxng.engines["mwmbl"]

    async def scenario():
        for _ in range(3):
            await run_search(SearchRequest(query=QUESTION), deps)
            await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S)

    run_in_virtual_time(scenario)

    assert searxng.asked_sources()[0] == {"yahoo", "seznam"}
    assert not set.union(*searxng.asked_sources()) & {"duckduckgo", "mwmbl"}
    missing = log_lines(caplog.records, "discovery_source_missing")
    assert sorted(name for line in missing for name in line["sources"]) == ["duckduckgo", "mwmbl"]


def test_source_that_disappears_between_two_searches_is_not_named_again(searxng, deps):
    async def scenario():
        await run_search(SearchRequest(query=QUESTION), deps)
        await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S)
        del searxng.engines["seznam"]
        await run_search(SearchRequest(query=QUESTION), deps)

    run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [
        {"mwmbl", "duckduckgo", "yahoo"},
        {"mwmbl", "bing", "duckduckgo"},
    ]


def test_source_that_disappears_during_the_wait_for_it_is_not_named(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(("yahoo", "bing"), ()))
    deps = discovery_deps(searxng, schedule)

    async def scenario():
        await discover_urls(deps)
        waiting = asyncio.create_task(discover_urls(deps))
        await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S / 2)
        del searxng.engines["yahoo"]
        await waiting

    run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"yahoo", "bing"}, {"bing"}]


@pytest.mark.parametrize(
    "config_answer", [None, httpx.Response(500)], ids=["source is missing", "config fails"]
)
def test_source_that_was_reserved_but_not_asked_is_free_again(searxng, state_path, config_answer):
    schedule = make_schedule(state_path, make_sources(("yahoo", "bing"), ()))
    deps = discovery_deps(searxng, schedule)

    async def scenario():
        await discover_urls(deps)
        waiting = asyncio.create_task(discover_urls(deps))
        await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S / 2)
        del searxng.engines["yahoo"]
        searxng.config_answer = config_answer
        with contextlib.suppress(SearchDependencyUnavailable):
            await waiting
        started_at = time.monotonic()
        reservation = await schedule.reserve(["yahoo"], RESERVATION_S)
        return reservation, time.monotonic() - started_at

    (reservation, waited_s), _ = run_in_virtual_time(scenario)

    assert reservation is not None
    assert waited_s <= PAUSE_AFTER_AN_ENGINE_S + WAKE_UP_TOLERANCE_S


def test_nothing_is_searched_when_config_lists_no_configured_source(searxng, deps):
    searxng.engines = {"google": StubbedEngine()}

    async def scenario():
        with contextlib.suppress(SearchDependencyUnavailable):
            await run_search(SearchRequest(query=QUESTION), deps)

    run_in_virtual_time(scenario)

    assert "/config" in searxng.paths
    assert "/search" not in searxng.paths


@pytest.mark.parametrize(
    "config_answer",
    [
        httpx.Response(500),
        httpx.Response(200, text="<html>starting</html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"engines": "duckduckgo"}),
    ],
    ids=["refused", "not JSON", "no object", "no list"],
)
def test_unusable_config_fails_the_search_without_a_search_request(searxng, deps, config_answer):
    searxng.config_answer = config_answer

    with pytest.raises(SearchDependencyUnavailable) as failure:
        run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert failure.value.dependency == "searxng"
    assert "/search" not in searxng.paths


def test_freshness_asks_only_sources_that_support_a_time_range(searxng, deps):
    run_in_virtual_time(run_search, SearchRequest(query=QUESTION, freshness="week"), deps)

    assert [(set(request.sources), request.time_range) for request in searxng.requests] == [
        ({"duckduckgo", "yahoo"}, "week")
    ]


def test_search_without_freshness_sends_no_time_range(searxng, deps):
    run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert [request.time_range for request in searxng.requests] == [None]


def test_refusal_is_reported_and_starts_a_rest(searxng, deps):
    searxng.engines["duckduckgo"].failure = REFUSAL

    response, _ = run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    stats = response.model_dump(mode="json")["stats"]
    assert stats["unresponsive_engines"] == [{"engine": "duckduckgo", "reason": REFUSAL}]
    assert stats["discovery_status"] == "degraded"
    assert [item["engine"] for item in stats["resting_engines"]] == ["duckduckgo"]
    assert response.stats.resting_engines[0].rest_ends_at.timestamp() == pytest.approx(
        EPOCH + 1 + REST_S[0], abs=CLOCK_TOLERANCE_S
    )
    assert stats["resting_engines"][0]["rest_ends_at"].startswith("2027-01-15T09:00:01")


def test_resting_source_that_was_not_asked_leaves_the_status_ok(searxng, schedule, deps):
    async def scenario():
        await refuse(schedule, "duckduckgo", "bing")
        return await run_search(SearchRequest(query=QUESTION), deps)

    response, _ = run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"mwmbl", "yahoo", "seznam"}]
    assert response.stats.discovery_status == "ok"
    assert response.stats.unresponsive_engines == []
    assert {item.engine for item in response.stats.resting_engines} == {"duckduckgo", "bing"}


def test_search_without_a_rest_lists_no_resting_engine(deps):
    response, _ = run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert response.model_dump(mode="json")["stats"]["resting_engines"] == []


def test_search_while_every_source_rests_says_that_no_provider_is_available(
    searxng, schedule, deps
):
    async def scenario():
        await refuse(schedule, "mwmbl", *ENGINES)
        return await run_search(SearchRequest(query=QUESTION), deps)

    response, _ = run_in_virtual_time(scenario)

    assert searxng.requests == []
    assert response.passages == []
    assert response.stats.discovery_status == "unavailable"
    assert response.stats.reason == "search_provider_unavailable"
    assert {item.engine for item in response.stats.resting_engines} == {"mwmbl", *ENGINES}


def test_refusal_in_the_second_step_is_reported(searxng, deps):
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    searxng.engines["bing"].failure = "too many requests"

    response, _ = run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert [item.engine for item in response.stats.unresponsive_engines] == ["bing"]
    assert [item.engine for item in response.stats.resting_engines] == ["bing"]


def test_searxng_that_does_not_answer_rests_no_source(searxng, schedule, deps):
    async def scenario():
        searxng.refused_queries = {QUESTION}
        for _ in range(4):
            with pytest.raises(SearchDependencyUnavailable):
                await run_search(SearchRequest(query=QUESTION), deps)
            await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S)
        return await schedule.resting()

    resting, _ = run_in_virtual_time(scenario)

    assert resting == {}


def test_cancelled_search_frees_its_sources_after_their_pause(searxng, state_path):
    deps = discovery_deps(searxng, make_schedule(state_path, make_sources(("yahoo",), ())))
    searxng.engines["yahoo"].seconds = 5

    async def scenario():
        cancelled = asyncio.create_task(run_search(SearchRequest(query=QUESTION), deps))
        await asyncio.sleep(2)
        cancelled.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cancelled
        await run_search(SearchRequest(query=QUESTION), deps)

    run_in_virtual_time(scenario)

    assert_waited(searxng.requests[1].started_at, 2 + PAUSE_AFTER_AN_ENGINE_S)


def test_source_cut_off_by_the_deadline_is_free_after_its_pause_and_does_not_rest(
    searxng, state_path
):
    schedule = make_schedule(state_path, make_sources(("yahoo",), ()))
    deps = discovery_deps(searxng, schedule)
    searxng.engines["yahoo"].seconds = NEVER

    async def scenario():
        with pytest.raises(SearchDependencyUnavailable):
            await run_search(SearchRequest(query=QUESTION), deps)
        searxng.engines["yahoo"].seconds = 1
        await run_search(SearchRequest(query=QUESTION), deps)
        return await schedule.resting()

    resting, _ = run_in_virtual_time(scenario)

    assert resting == {}
    assert_waited(searxng.requests[1].started_at, STAGE_DEADLINE_S + PAUSE_AFTER_AN_ENGINE_S)


def judge(searxng, state_path, results, *, query=QUESTION, question=QUESTION):
    searxng.engines["duckduckgo"].results = results
    schedule = make_schedule(state_path, make_sources(("duckduckgo", "yahoo"), ()))

    async def scenario():
        return await discover_urls(
            discovery_deps(searxng, schedule), query, query=question, max_urls=1
        )

    discovered, _ = run_in_virtual_time(scenario)
    assert searxng.asked_sources() == [{"duckduckgo", "yahoo"}]
    return discovered


def assert_dropped(discovered, results):
    assert not discovered.urls & urls_of(results)
    assert discovered.unresponsive == {("duckduckgo", "off_topic")}


def assert_kept(discovered, results):
    assert discovered.urls >= urls_of(results)
    assert discovered.unresponsive == set()


def test_off_topic_answer_is_dropped_and_reported(searxng, state_path):
    results = off_topic("duckduckgo", 10)

    discovered = judge(searxng, state_path, results)

    assert_dropped(discovered, results)
    assert discovered.urls == found(searxng, "yahoo")


def test_url_that_another_source_also_found_stays(searxng, state_path):
    shared = off_topic("shared", 1)
    searxng.engines["yahoo"].results = on_topic("yahoo", QUESTION, 5) + shared

    discovered = judge(searxng, state_path, off_topic("duckduckgo", 10) + shared)

    assert discovered.urls == urls_of(on_topic("yahoo", QUESTION, 5) + shared)
    assert discovered.unresponsive == {("duckduckgo", "off_topic")}


@pytest.mark.parametrize(
    "matching",
    [
        lambda index: web_result(f"https://a.test/{index}", "Why HEAT moves"),
        lambda index: web_result(f"https://a.test/{index}", "Guide", "It gets cold outside."),
        lambda index: web_result(f"https://a.test/climates/{index}", "Guide"),
    ],
    ids=["title", "snippet", "URL"],
)
@pytest.mark.parametrize(("matches", "judgement"), [(1, assert_dropped), (2, assert_kept)])
def test_two_of_five_results_with_a_word_of_the_question_are_on_topic(
    searxng, state_path, matching, matches, judgement
):
    results = [matching(index) for index in range(matches)]
    results += off_topic("duckduckgo", 5 - matches)

    judgement(judge(searxng, state_path, results), results)


def test_off_topic_answer_beside_empty_ones_is_dropped_and_the_question_goes_on(searxng, deps):
    searxng.engines["duckduckgo"].results = off_topic("duckduckgo", 10)
    give_few_results(searxng, "mwmbl", "yahoo", count=0)

    async def scenario():
        return await discover_urls(deps)

    discovered, _ = run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"mwmbl", "duckduckgo", "yahoo"}, {"seznam", "bing"}]
    assert discovered.urls == found(searxng, "seznam") | found(searxng, "bing")
    assert discovered.unresponsive == {("duckduckgo", "off_topic")}
    assert discovered.stats.discovery_status == "degraded"


def test_url_that_only_off_topic_sources_share_is_dropped(searxng, deps):
    shared = off_topic("shared", 10)
    searxng.engines["duckduckgo"].results = searxng.engines["yahoo"].results = shared

    async def scenario():
        return await discover_urls(deps)

    discovered, _ = run_in_virtual_time(scenario)

    assert discovered.urls == found(searxng, "mwmbl")
    assert discovered.unresponsive == {("duckduckgo", "off_topic"), ("yahoo", "off_topic")}


def test_question_in_a_script_without_word_spaces_judges_no_source(searxng, state_path):
    question = "京都の紅葉の見頃を教えてください"
    results = off_topic("duckduckgo", 10)

    assert_kept(judge(searxng, state_path, results, query=question, question=question), results)


def test_fewer_than_five_results_are_not_judged(searxng, state_path):
    results = off_topic("duckduckgo", 4)

    assert_kept(judge(searxng, state_path, results), results)


def test_only_the_first_ten_results_of_a_source_are_compared(searxng, state_path):
    results = off_topic("duckduckgo", 10) + on_topic("duckduckgo", QUESTION, 5)

    assert_dropped(judge(searxng, state_path, results), results)


def test_first_ten_results_follow_the_order_of_the_source(searxng, state_path):
    shared = on_topic("shared", QUESTION, 3)
    searxng.engines["yahoo"].results = shared + on_topic("yahoo", QUESTION, 5)
    results = off_topic("duckduckgo", 10)

    discovered = judge(searxng, state_path, results + shared)

    assert_dropped(discovered, results)
    assert discovered.urls >= urls_of(shared)


@pytest.mark.parametrize("question", ["how to fix it", "is c++ or go ok"])
def test_question_without_a_long_word_judges_no_source(searxng, state_path, question):
    results = off_topic("duckduckgo", 10)

    assert_kept(judge(searxng, state_path, results, query=question, question=question), results)


def test_short_words_do_not_make_a_result_match(searxng, state_path):
    question = "how do zfs and btrfs differ"
    results = [
        web_result(f"https://a.test/{index}", "How do you do and why zfs") for index in range(10)
    ]

    assert_dropped(judge(searxng, state_path, results, query=question, question=question), results)


def test_every_source_off_topic_keeps_all_results(searxng, state_path):
    results = off_topic("duckduckgo", 10)
    searxng.engines["yahoo"].results = off_topic("yahoo", 10)

    discovered = judge(searxng, state_path, results)

    assert_kept(discovered, results + off_topic("yahoo", 10))


@pytest.mark.parametrize(
    ("question", "title"),
    [
        ("recetas de cocido madrileño", "MADRILENO"),
        ("recetas de cocido madrileno", "Madrileño"),
        ("horario del Café Gijón", "cafe"),
    ],
)
def test_accents_and_case_do_not_matter(searxng, state_path, question, title):
    results = [web_result(f"https://a.test/{index}", title) for index in range(5)]

    assert_kept(judge(searxng, state_path, results, query=question, question=question), results)


@pytest.mark.parametrize(
    ("title", "judgement"), [(OTHER_QUERY, assert_kept), (QUESTION, assert_dropped)]
)
def test_results_are_compared_with_the_subquery_and_not_with_the_question(
    searxng, state_path, title, judgement
):
    results = [web_result(f"https://a.test/{index}", title) for index in range(5)]

    judgement(judge(searxng, state_path, results, query=OTHER_QUERY), results)


@pytest.mark.parametrize(
    ("first_query", "is_dropped"), [(QUESTION, True), (OTHER_QUERY, False)]
)
def test_off_topic_answer_of_the_second_step_is_dropped_beside_sources_with_the_same_question(
    searxng, state_path, first_query, is_dropped
):
    engines = ("duckduckgo", "yahoo", "seznam")
    deps = discovery_deps(searxng, make_schedule(state_path, make_sources(engines)))
    give_few_results(searxng, "mwmbl", "duckduckgo", "yahoo")
    unrelated = off_topic("seznam", 10)
    searxng.engines["seznam"].results = unrelated

    async def scenario():
        return await discover_urls(deps, first_query)

    discovered, _ = run_in_virtual_time(scenario)

    assert searxng.asked_sources()[1] == {"seznam"}
    assert discovered.urls == {
        *found(searxng, "mwmbl", first_query),
        *found(searxng, "duckduckgo", first_query),
        *found(searxng, "yahoo", first_query),
        *(() if is_dropped else urls_of(unrelated)),
    }
    assert discovered.unresponsive == ({("seznam", "off_topic")} if is_dropped else set())


def test_answer_of_the_second_step_shows_that_the_first_one_was_off_topic(searxng, state_path):
    sources = make_sources(("yahoo", "seznam", "bing"), open_sources=())
    deps = discovery_deps(searxng, make_schedule(state_path, sources))
    searxng.engines["yahoo"].results = off_topic("yahoo", 10)
    searxng.engines["seznam"].results = off_topic("seznam", 10)

    async def scenario():
        return await discover_urls(deps, domains=["bing-0.test"])

    discovered, _ = run_in_virtual_time(scenario)

    assert searxng.asked_sources() == [{"yahoo", "seznam"}, {"bing"}]
    assert discovered.urls == found(searxng, "bing")
    assert discovered.unresponsive == {("yahoo", "off_topic"), ("seznam", "off_topic")}


def test_off_topic_urls_do_not_count_as_found(searxng, deps):
    searxng.engines["duckduckgo"].results = off_topic("duckduckgo", 10)
    give_few_results(searxng, "mwmbl", "yahoo", count=2)

    response, _ = run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert [request.query for request in searxng.requests] == [QUESTION, QUESTION]
    assert [(item.engine, item.reason) for item in response.stats.unresponsive_engines] == [
        ("duckduckgo", "off_topic")
    ]


def test_off_topic_answers_start_no_rest(searxng, state_path):
    schedule = make_schedule(state_path, make_sources(("duckduckgo", "yahoo"), ()))
    deps = discovery_deps(searxng, schedule)
    searxng.engines["duckduckgo"].results = off_topic("duckduckgo", 10)

    async def scenario():
        for _ in range(5):
            await run_search(SearchRequest(query=QUESTION), deps)
            await asyncio.sleep(PAUSE_AFTER_AN_ENGINE_S)
        return await schedule.resting()

    resting, _ = run_in_virtual_time(scenario)

    assert resting == {}
    assert searxng.asked_sources() == [{"duckduckgo", "yahoo"}] * 5


def test_every_request_to_a_source_writes_one_log_line(searxng, deps, caplog):
    caplog.set_level(logging.INFO)
    give_few_results(searxng, *searxng.engines, count=0)
    searxng.engines["bing"].seconds = 3

    async def scenario():
        await discover_urls(deps, OTHER_QUERY, backup=StubbedBackup(seconds=2))

    run_in_virtual_time(scenario)

    lines = log_lines(caplog.records, "discovery_request")
    assert [(sorted(line["sources"]), line["query_hash"]) for line in lines] == [
        (["duckduckgo", "mwmbl", "yahoo"], query_hash(OTHER_QUERY)),
        (["bing", "seznam"], query_hash(QUESTION)),
        ([BACKUP_SOURCE.name], query_hash(QUESTION)),
    ]
    assert [line["elapsed_ms"] for line in lines] == pytest.approx([1000, 3000, 2000], abs=5)
    assert not any(QUESTION in str(line) or OTHER_QUERY in str(line) for line in lines)


def test_request_that_gets_no_answer_also_writes_its_log_line(searxng, deps, caplog):
    caplog.set_level(logging.INFO)
    searxng.refused_queries = {QUESTION}

    with pytest.raises(SearchDependencyUnavailable):
        run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)

    assert len(log_lines(caplog.records, "discovery_request")) == len(searxng.requests)


def test_log_line_says_when_the_request_started(searxng, state_path, caplog):
    caplog.set_level(logging.INFO)
    schedule = SourceSchedule(
        str(state_path), make_sources(), rest_s=REST_S, reservation_s=RESERVATION_S
    )
    for engine in searxng.engines.values():
        engine.seconds = 0

    before = time.time()
    anyio.run(run_search, SearchRequest(query=QUESTION), discovery_deps(searxng, schedule))
    after = time.time()

    [line] = log_lines(caplog.records, "discovery_request")
    assert before - 0.01 <= line["started_at"] <= after + 0.01


def test_default_test_deps_ask_at_once_and_only_once():
    async def scenario():
        for _ in range(3):
            await run_search(SearchRequest(query=QUESTION), fakes.deps())

    _, elapsed_s = run_in_virtual_time(scenario)

    assert elapsed_s == 0
