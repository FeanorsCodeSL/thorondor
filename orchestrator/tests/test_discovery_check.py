import re
import time

import httpx
import pytest

from orchestrator.discovery_check import (
    QUESTION,
    CheckResult,
    check_candidate,
    check_service,
    main,
)
from orchestrator.models import SearchResponse, SearchStats
from orchestrator.tests.discovery_stub import (
    BACKUP_SOURCE,
    ENGINE_PAUSE_S,
    PAUSE_AFTER_AN_ENGINE_S,
    REFUSAL,
    RESERVATION_S,
    assert_waited,
    make_schedule,
    make_sources,
    refuse,
)
from orchestrator.tests.searxng_stub import (
    StubbedEngine,
    StubbedSearxng,
    assert_paced,
    off_topic,
    on_topic,
    searxng_discovery,
    web_result,
)
from orchestrator.tests.test_settings import load_shipped_settings
from orchestrator.tests.virtual_time import run_in_virtual_time

CHECK_TIME_S = 30.0
CANDIDATE_URL = "http://thorondor-searxng-run-1:8080"
SEARXNG_SOURCES = ("mwmbl", "duckduckgo", "stackoverflow")


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    yield stub
    assert stub.violations == []


@pytest.fixture
def check(searxng, tmp_path, capsys):
    path = tmp_path / "discovery.sqlite3"

    def run(engines=("duckduckgo", "yahoo"), prepare=None, extra=()):
        async def scenario():
            if prepare is not None:
                await prepare(make_schedule(path, make_sources(engines=engines)))
            started = time.monotonic()
            schedule = make_schedule(path, make_sources(engines=engines, extra=extra))
            result = await check_candidate(searxng_discovery(searxng), schedule, CHECK_TIME_S)
            return result, time.monotonic() - started

        (result, elapsed_s), _ = run_in_virtual_time(scenario)
        return result, elapsed_s, capsys.readouterr().out.splitlines()

    run.path = path
    return run


def source_lines(lines):
    return {
        re.search(r"source=(\S+)", line)[1]: line
        for line in lines
        if line.startswith("source_check ")
    }


@pytest.mark.parametrize(
    ("asked", "passing", "expected"),
    [
        (2, 2, CheckResult.PASSED),
        (2, 1, CheckResult.FAILED),
        (3, 2, CheckResult.PASSED),
        (3, 1, CheckResult.FAILED),
        (3, 0, CheckResult.FAILED),
        (4, 2, CheckResult.PASSED),
        (5, 2, CheckResult.FAILED),
    ],
)
def test_candidate_needs_two_sources_and_half_of_those_asked(
    searxng, check, asked, passing, expected
):
    names = ("mwmbl", "duckduckgo", "yahoo", "seznam", "bing")[:asked]
    for name in names[passing:]:
        searxng.engines[name].failure = "timeout"

    result, _, lines = check(engines=names[1:])

    assert result is expected
    assert sorted(name for sources in searxng.asked_sources() for name in sources) == sorted(names)
    assert f"passed={passing} asked={asked}" in lines[-1]
    assert lines[-1].startswith("candidate_check result=")


def test_candidate_with_off_topic_answers_is_refused(searxng, check):
    for name in ("mwmbl", "duckduckgo", "yahoo"):
        searxng.engines[name].results = off_topic(name)

    result, _, lines = check()

    assert result is CheckResult.FAILED
    assert all("matching=0" in line for line in source_lines(lines).values())


@pytest.mark.parametrize(
    ("results", "passes"),
    [
        (on_topic("own", QUESTION, 4), False),
        (on_topic("own", QUESTION, 1) + off_topic("own", 9), False),
        (on_topic("own", QUESTION, 2) + off_topic("own", 3), True),
    ],
)
def test_source_passes_with_five_results_of_which_two_match(searxng, check, results, passes):
    searxng.engines["duckduckgo"].results = results

    result, _, lines = check(engines=("duckduckgo",))

    assert result is (CheckResult.PASSED if passes else CheckResult.FAILED)
    assert f"result={'passed' if passes else 'failed'}" in source_lines(lines)["duckduckgo"]


def test_one_source_to_ask_decides_nothing_and_is_not_asked(searxng, check):
    result, _, lines = check(prepare=lambda schedule: refuse(schedule, "duckduckgo", "yahoo"))

    assert result is CheckResult.UNDECIDED
    assert searxng.requests == []
    assert "result=undecided" in lines[-1]


def test_resting_source_is_not_asked_and_does_not_count(searxng, check):
    result, _, lines = check(prepare=lambda schedule: refuse(schedule, "yahoo"))

    assert result is CheckResult.PASSED
    assert sorted(searxng.asked_sources(), key=min) == [{"duckduckgo"}, {"mwmbl"}]
    assert "result=not_asked" in source_lines(lines)["yahoo"]
    assert "asked=2" in lines[-1]


def test_refusal_of_the_candidate_starts_a_rest_in_the_shared_state(searxng, check):
    searxng.engines["yahoo"].failure = REFUSAL

    result, _, lines = check()

    async def resting():
        return await make_schedule(check.path).resting()

    assert result is CheckResult.PASSED
    assert list(run_in_virtual_time(resting)[0]) == ["yahoo"]
    assert REFUSAL in source_lines(lines)["yahoo"]


def test_check_keeps_the_pause_after_a_request_of_the_service(searxng, check):
    async def service_just_asked(schedule):
        reservation = await schedule.reserve(["duckduckgo"], 0)
        await schedule.release(reservation, [])

    result, elapsed_s, _ = check(prepare=service_just_asked)

    assert result is CheckResult.PASSED
    assert_waited(elapsed_s, PAUSE_AFTER_AN_ENGINE_S + searxng.engines["duckduckgo"].seconds)
    assert_paced(searxng.requests, dict.fromkeys(searxng.engines, ENGINE_PAUSE_S))


def test_source_that_the_service_keeps_busy_does_not_count(searxng, check):
    async def service_is_asking(schedule):
        await schedule.reserve(["duckduckgo"], 0)

    result, elapsed_s, lines = check(prepare=service_is_asking)

    assert result is CheckResult.PASSED
    assert elapsed_s <= RESERVATION_S + CHECK_TIME_S
    assert "result=not_asked" in source_lines(lines)["duckduckgo"]
    assert "passed=2 asked=2" in lines[-1]


def test_topic_sources_and_the_browser_backup_are_never_asked(searxng, check):
    result, _, lines = check(extra=(BACKUP_SOURCE,))

    assert result is CheckResult.PASSED
    assert set(source_lines(lines)) == {"mwmbl", "duckduckgo", "yahoo"}


def test_candidate_that_lists_no_configured_source_is_refused(searxng, check):
    searxng.engines = {"other": StubbedEngine()}

    result, _, lines = check()

    assert result is CheckResult.FAILED
    assert searxng.requests == []
    assert all("reason=not_listed" in line for line in source_lines(lines).values())


@pytest.mark.parametrize("answer", [httpx.Response(200, json={}), httpx.Response(200, text="")])
def test_candidate_with_an_unreadable_configuration_is_refused(searxng, check, answer):
    searxng.config_answer = answer

    result, _, lines = check()

    assert result is CheckResult.FAILED
    assert "passed=0 asked=3" in lines[-1]


def test_candidate_that_does_not_answer_is_refused(searxng, check):
    searxng.is_down = True

    assert check()[0] is CheckResult.FAILED


def test_report_holds_no_question_and_one_line_for_each_source(searxng, check):
    searxng.engines["yahoo"].failure = f"parser failed\nfor {QUESTION} <b>"

    _, _, lines = check()

    assert len(lines) == len(("mwmbl", "duckduckgo", "yahoo", "summary"))
    assert QUESTION not in "\n".join(lines)
    assert all(re.fullmatch(r"\w+( \w+=[\w.-]+)+", line) for line in lines), lines


def search_answer(engines=("duckduckgo",), passages=1):
    return SearchResponse.model_validate(
        {
            "query": QUESTION,
            "passages": [
                {"text": "text", "score": 1.0, "token_count": 1, "citation_id": 1}
            ]
            * passages,
            "citations": [],
            "stats": SearchStats(
                engine_contributions=[
                    {"engine": engine, "contribution_count": 5} for engine in engines
                ]
            ),
        }
    ).model_dump(mode="json")


def check_answer(respond, capsys):
    requests = []

    def handle(request):
        requests.append(request)
        return respond(request)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await check_service(client, SEARXNG_SOURCES)

    result, _ = run_in_virtual_time(scenario)
    return result, requests, capsys.readouterr().out.splitlines()


def test_service_passes_with_a_passage_and_a_result_from_searxng(capsys):
    answer = httpx.Response(200, json=search_answer(("duckduckgo", BACKUP_SOURCE.name)))

    result, [request], [line] = check_answer(lambda _request: answer, capsys)

    assert result is CheckResult.PASSED
    assert (request.method, request.url.path) == ("POST", "/v1/search")
    assert line == "service_check result=passed passages=1 searxng_results=5"


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(200, json=search_answer(passages=0)),
        httpx.Response(200, json=search_answer(engines=())),
        httpx.Response(200, json=search_answer(engines=(BACKUP_SOURCE.name,))),
        httpx.Response(200, text="no search answer"),
        httpx.Response(503, json={"error": "searxng_unavailable"}),
    ],
)
def test_service_fails_without_a_passage_or_a_result_from_searxng(answer, capsys):
    result, _, [line] = check_answer(lambda _request: answer, capsys)

    assert result is CheckResult.FAILED
    assert line.startswith("service_check result=failed")
    assert QUESTION not in line


def test_service_that_does_not_answer_fails(capsys):
    def refuse_connection(request):
        raise httpx.ConnectError("connection refused", request=request)

    assert check_answer(refuse_connection, capsys)[0] is CheckResult.FAILED


@pytest.fixture
def shipped_command(monkeypatch, tmp_path, searxng):
    hosts = []

    async def answer(request):
        hosts.append(request.url.host)
        if request.url.path == "/v1/search":
            return httpx.Response(200, json=search_answer())
        return await searxng(request)

    class StubbedAsyncClient(httpx.AsyncClient):
        def __init__(self, *_args, **_kwargs):
            super().__init__(transport=httpx.MockTransport(answer))

    for engine in searxng.engines.values():
        engine.seconds = 0
    monkeypatch.setattr(httpx, "AsyncClient", StubbedAsyncClient)
    load_shipped_settings(monkeypatch, (".env.example",))
    monkeypatch.setenv("DISCOVERY_STATE_PATH", str(tmp_path / "state" / "discovery.sqlite3"))
    return hosts


def test_command_asks_the_shipped_sources_of_the_named_searxng(shipped_command, searxng):
    assert main(["--searxng-url", CANDIDATE_URL]) == CheckResult.PASSED

    assert set(shipped_command) == {"thorondor-searxng-run-1"}
    assert sorted(name for sources in searxng.asked_sources() for name in sources) == [
        "duckduckgo",
        "mwmbl",
        "seznam",
        "yahoo",
    ]


def test_command_tells_a_refused_candidate_from_one_it_cannot_judge(
    shipped_command, searxng, monkeypatch
):
    searxng.engines = {"unknown": StubbedEngine(results=[web_result("https://a.test/")])}
    refused = main(["--searxng-url", CANDIDATE_URL])
    monkeypatch.setenv("DISCOVERY_ENGINES", "mwmbl")
    undecided = main(["--searxng-url", CANDIDATE_URL])

    assert (refused, undecided) == (CheckResult.FAILED, CheckResult.UNDECIDED)
    assert len({CheckResult.PASSED, refused, undecided, 1, 2}) == 5


def test_command_checks_the_service_in_its_own_container(shipped_command):
    assert main(["--service"]) == CheckResult.PASSED
    assert shipped_command == ["127.0.0.1"]


@pytest.mark.parametrize("arguments", [[], ["--service", "--searxng-url", CANDIDATE_URL]])
def test_command_needs_exactly_one_target(arguments):
    with pytest.raises(SystemExit) as error:
        main(arguments)

    assert error.value.code == 2


def test_command_forwards_searxng_config_cache_ttl(shipped_command, searxng, monkeypatch):
    monkeypatch.setenv("SEARXNG_CONFIG_CACHE_TTL_S", "5")
    assert main(["--searxng-url", CANDIDATE_URL]) == CheckResult.PASSED
    cached_hits = searxng.paths.count("/config")

    searxng.paths.clear()
    monkeypatch.setenv("SEARXNG_CONFIG_CACHE_TTL_S", "0")
    assert main(["--searxng-url", CANDIDATE_URL]) == CheckResult.PASSED
    uncached_hits = searxng.paths.count("/config")

    assert cached_hits == 1
    assert uncached_hits > cached_hits
