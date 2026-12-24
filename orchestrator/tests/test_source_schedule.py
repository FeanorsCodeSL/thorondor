import asyncio
import contextlib
import json
import logging
import multiprocessing
import os
import sqlite3
import stat
import time
from itertools import pairwise

import pytest

from orchestrator.source_schedule import (
    Allowance,
    Source,
    SourceSchedule,
    configured_sources,
)
from orchestrator.tests.discovery_stub import (
    BROWSER,
    ENGINES,
    PAUSE_AFTER_AN_ENGINE_S,
    REFUSAL,
    RESERVATION_S,
    REST_S,
    WAKE_UP_TOLERANCE_S,
    assert_waited,
    make_schedule,
    make_sources,
    refuse,
    virtual_now,
)
from orchestrator.tests.searxng_stub import CLOCK_TOLERANCE_S
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import DiscoveryEngineFailure

DAY_S = 86_400
FIRST_REST_S, SECOND_REST_S, THIRD_REST_S = REST_S
AFTER_THE_FIRST_REST_S = FIRST_REST_S + 1
AFTER_A_PAUSE_S = PAUSE_AFTER_AN_ENGINE_S + 1
LONGEST_PAUSE_OF_AN_ENGINE_S = 14


@pytest.fixture
def state_path(tmp_path):
    return tmp_path / "discovery-state.sqlite3"


async def ask(schedule, *names, failure=None, seconds=1.0, wait_s=0.0):
    reservation = await schedule.reserve(names, wait_s)
    assert reservation is not None, f"none of {names} is free"
    await asyncio.sleep(seconds)
    failures = (
        [DiscoveryEngineFailure(name, failure) for name in reservation.sources]
        if failure is not None
        else []
    )
    await schedule.release(reservation, failures)
    return set(reservation.sources)


async def ask_repeatedly(schedule, name, *failures):
    for failure in failures:
        await ask(schedule, name, failure=failure)
        await asyncio.sleep(AFTER_A_PAUSE_S)


async def seconds_until_free(schedule, name, wait_s=120.0):
    started = virtual_now()
    reservation = await schedule.reserve([name], wait_s)
    assert reservation is not None, f"{name} did not become free in {wait_s} s"
    return virtual_now() - started


async def is_free(schedule, name):
    return await schedule.reserve([name], 0) is not None


def test_configured_sources_have_the_pauses_and_allowances_of_the_design():
    sources = configured_sources(("mwmbl", "keenable"), ENGINES, 10)

    assert {
        source.name: (source.group, source.pause_s, source.max_jitter_s, source.allowance)
        for source in sources
    } == {
        "mwmbl": ("open", 1, 0, Allowance(1000, 30 * DAY_S)),
        "keenable": ("open", 1, 0, Allowance(1000, 3600)),
        "duckduckgo": ("engine", 10, 4, None),
        "yahoo": ("engine", 10, 4, None),
        "seznam": ("engine", 10, 4, None),
        "bing": ("engine", 10, 4, None),
        "stackoverflow": ("code", 6, 0, Allowance(300, DAY_S)),
        "github": ("code", 6, 0, None),
        "mdn": ("code", 6, 0, None),
        "arxiv": ("science", 3, 0, None),
        "wikipedia": ("science", 3, 0, None),
    }


def test_sources_that_an_operator_adds_get_the_pause_of_their_group():
    sources = {
        source.name: source for source in configured_sources(("own-api",), ("qwant", "yahoo"), 7)
    }

    assert (sources["own-api"].group, sources["own-api"].pause_s) == ("open", 1)
    assert sources["own-api"].allowance is None
    assert (sources["qwant"].group, sources["qwant"].pause_s) == ("engine", 7)
    assert sources["yahoo"].pause_s == 7
    assert "duckduckgo" not in sources and "mwmbl" not in sources


def test_source_that_is_configured_twice_keeps_its_first_group():
    sources = configured_sources(("mwmbl",), ("mwmbl", "wikipedia"), 7)

    assert [(source.name, source.group) for source in sources if source.name != "mwmbl"][0] == (
        "wikipedia",
        "engine",
    )
    assert [source.name for source in sources].count("wikipedia") == 1
    assert [source.group for source in sources if source.name == "mwmbl"] == ["open"]


def test_reservation_takes_every_free_program_interface_and_two_engines(state_path):
    async def scenario():
        schedule = make_schedule(state_path, make_sources(open_sources=("mwmbl", "keenable")))
        reservation = await schedule.reserve(("mwmbl", "keenable", *ENGINES), 0)
        return reservation.sources

    sources, _ = run_in_virtual_time(scenario)

    assert sorted(sources) == ["duckduckgo", "keenable", "mwmbl", "yahoo"]


def test_engines_that_were_asked_least_recently_come_first(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        first = await ask(schedule, *ENGINES)
        second = await ask(schedule, *ENGINES)
        await asyncio.sleep(60)
        third = await ask(schedule, "yahoo", "seznam")
        await asyncio.sleep(60)
        return [first, second, third, await ask(schedule, *ENGINES)]

    asked, _ = run_in_virtual_time(scenario)

    assert asked == [
        {"duckduckgo", "yahoo"},
        {"seznam", "bing"},
        {"yahoo", "seznam"},
        {"duckduckgo", "bing"},
    ]


@pytest.mark.parametrize(
    ("name", "random", "pause_s"),
    [
        ("yahoo", 0.0, 10),
        ("yahoo", 0.5, 12),
        ("yahoo", 0.75, 13),
        ("mwmbl", 0.75, 1),
        ("stackoverflow", 0.75, 6),
        ("arxiv", 0.75, 3),
    ],
)
def test_pause_runs_from_the_end_of_a_request_to_the_start_of_the_next(
    state_path, name, random, pause_s
):
    async def scenario():
        schedule = make_schedule(state_path, random=random)
        await ask(schedule, name, seconds=5)
        return await seconds_until_free(schedule, name)

    waited_s, _ = run_in_virtual_time(scenario)

    assert_waited(waited_s, pause_s)


def test_source_with_an_open_request_is_not_free(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        await schedule.reserve(["yahoo"], 0)
        await asyncio.sleep(5)
        started = virtual_now()
        second = await schedule.reserve(["yahoo"], 3)
        return second, virtual_now() - started

    (second, waited_s), _ = run_in_virtual_time(scenario)

    assert second is None
    assert_waited(waited_s, 3)


@pytest.mark.parametrize(
    ("first", "second", "pause_s"),
    [("duckduckgo", BROWSER.name, 12), (BROWSER.name, "duckduckgo", 30)],
)
def test_two_sources_of_one_provider_share_the_open_request_and_the_pause(
    state_path, first, second, pause_s
):
    async def scenario():
        schedule = make_schedule(state_path, make_sources(extra=[BROWSER]))
        reservation = await schedule.reserve([first], 0)
        free_during_the_request = await is_free(schedule, second)
        await schedule.release(reservation, [])
        return free_during_the_request, await seconds_until_free(schedule, second)

    (free_during_the_request, waited_s), _ = run_in_virtual_time(scenario)

    assert free_during_the_request is False
    assert_waited(waited_s, pause_s)


def test_refusal_of_an_engine_does_not_rest_the_backup_of_its_provider(state_path):
    async def scenario():
        schedule = make_schedule(state_path, make_sources(extra=[BROWSER]))
        await refuse(schedule, "duckduckgo")
        await asyncio.sleep(AFTER_A_PAUSE_S)
        return set(await schedule.resting()), await is_free(schedule, BROWSER.name)

    (resting, backup_is_free), _ = run_in_virtual_time(scenario)

    assert resting == {"duckduckgo"}
    assert backup_is_free


def test_wait_ends_with_the_first_source_that_becomes_free(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "stackoverflow", "mwmbl")
        started = virtual_now()
        reservation = await schedule.reserve(["stackoverflow", "mwmbl"], 60)
        return reservation.sources, virtual_now() - started

    (sources, waited_s), _ = run_in_virtual_time(scenario)

    assert list(sources) == ["mwmbl"]
    assert_waited(waited_s, 1)


def test_free_program_interface_waits_for_the_first_engine_that_only_pauses(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo")
        await ask(schedule, "seznam", seconds=5)
        started = virtual_now()
        reservation = await schedule.reserve(["mwmbl", "yahoo", "seznam"], 60)
        return reservation.sources, virtual_now() - started

    (sources, waited_s), _ = run_in_virtual_time(scenario)

    assert set(sources) == {"mwmbl", "yahoo"}
    assert_waited(waited_s, PAUSE_AFTER_AN_ENGINE_S - 5)


@pytest.mark.parametrize(
    ("failure", "wait_s"),
    [(REFUSAL, 60), (None, PAUSE_AFTER_AN_ENGINE_S - 1)],
    ids=["resting", "no time left"],
)
def test_free_program_interface_does_not_wait_for_an_engine_that_comes_too_late(
    state_path, failure, wait_s
):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo", failure=failure)
        started = virtual_now()
        reservation = await schedule.reserve(["mwmbl", "yahoo"], wait_s)
        return reservation.sources, virtual_now() - started

    (sources, waited_s), _ = run_in_virtual_time(scenario)

    assert list(sources) == ["mwmbl"]
    assert waited_s == 0


def test_free_program_interface_waits_for_an_engine_no_longer_than_one_pause(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        await schedule.reserve(["yahoo"], 0)
        started = virtual_now()
        reservation = await schedule.reserve(["mwmbl", "yahoo"], 60)
        return reservation.sources, virtual_now() - started

    (sources, waited_s), _ = run_in_virtual_time(scenario)

    assert list(sources) == ["mwmbl"]
    assert_waited(waited_s, LONGEST_PAUSE_OF_AN_ENGINE_S)


@pytest.mark.parametrize("failure", [None, REFUSAL], ids=["paused", "resting"])
def test_nothing_is_waited_for_when_no_source_can_become_free_in_time(state_path, failure):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo", failure=failure)
        started = virtual_now()
        reservation = await schedule.reserve(["yahoo"], PAUSE_AFTER_AN_ENGINE_S - 1)
        return reservation, virtual_now() - started

    (reservation, waited_s), _ = run_in_virtual_time(scenario)

    assert reservation is None
    assert waited_s == 0


def test_reservation_among_no_names_is_none(state_path):
    async def scenario():
        return await make_schedule(state_path).reserve([], 60)

    reservation, waited_s = run_in_virtual_time(scenario)

    assert reservation is None
    assert waited_s == 0


@pytest.mark.parametrize(
    "reason",
    [
        "CAPTCHA",
        "too many requests",
        "access denied",
        "Suspended: CAPTCHA",
        "Suspended: access denied",
    ],
)
def test_refusal_starts_a_rest_of_an_hour(state_path, reason):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo", failure=reason)
        rest_s = (await schedule.resting())["yahoo"] - virtual_now()
        await asyncio.sleep(FIRST_REST_S - 1)
        free_before_the_end = await is_free(schedule, "yahoo")
        await asyncio.sleep(2)
        return (
            rest_s,
            free_before_the_end,
            await schedule.resting(),
            await is_free(schedule, "yahoo"),
        )

    (rest_s, free_before_the_end, resting, free_after_the_end), _ = run_in_virtual_time(scenario)

    assert rest_s == pytest.approx(FIRST_REST_S, abs=CLOCK_TOLERANCE_S)
    assert free_before_the_end is False
    assert resting == {}
    assert free_after_the_end


def test_refusals_in_a_row_start_longer_rests_up_to_a_day(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        rests = []
        for _ in range(4):
            await ask(schedule, "yahoo", failure=REFUSAL)
            rests.append((await schedule.resting())["yahoo"] - virtual_now())
            await asyncio.sleep(rests[-1] + 1)
        return rests

    rests, _ = run_in_virtual_time(scenario)

    assert rests == pytest.approx(
        [FIRST_REST_S, SECOND_REST_S, THIRD_REST_S, THIRD_REST_S], abs=CLOCK_TOLERANCE_S
    )


@pytest.mark.parametrize(
    ("between", "rest_s"),
    [((None,), FIRST_REST_S), (("timeout",), SECOND_REST_S)],
    ids=["an answer resets the count", "a timeout keeps the count"],
)
def test_only_an_answer_ends_the_row_of_refusals(state_path, between, rest_s):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo", failure=REFUSAL)
        await asyncio.sleep(AFTER_THE_FIRST_REST_S)
        await ask_repeatedly(schedule, "yahoo", *between)
        await ask(schedule, "yahoo", failure=REFUSAL)
        return (await schedule.resting())["yahoo"] - virtual_now()

    second_rest_s, _ = run_in_virtual_time(scenario)

    assert second_rest_s == pytest.approx(rest_s, abs=CLOCK_TOLERANCE_S)


@pytest.mark.parametrize(
    ("failures", "rests"),
    [
        (("HTTP error", "parsing error"), False),
        (("HTTP error", "server API error", "unexpected crash"), True),
        (("HTTP error", "HTTP error", None, "HTTP error", "HTTP error"), False),
        (("HTTP error", "timeout", "HTTP error", "timeout", "HTTP error"), True),
        (("timeout",) * 6, False),
    ],
    ids=[
        "two failures",
        "three failures",
        "an answer between them",
        "timeouts between them",
        "only timeouts",
    ],
)
def test_three_other_failures_in_a_row_count_as_a_refusal(state_path, failures, rests):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask_repeatedly(schedule, "yahoo", *failures)
        return await schedule.resting()

    resting, _ = run_in_virtual_time(scenario)

    assert set(resting) == ({"yahoo"} if rests else set())


def test_three_failures_after_a_rest_count_as_the_next_refusal(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        await ask_repeatedly(schedule, "yahoo", *["HTTP error"] * 3)
        await asyncio.sleep(AFTER_THE_FIRST_REST_S)
        await ask_repeatedly(schedule, "yahoo", *["HTTP error"] * 2)
        after_two = await schedule.resting()
        await ask(schedule, "yahoo", failure="HTTP error")
        return after_two, (await schedule.resting())["yahoo"] - virtual_now()

    (after_two, rest_s), _ = run_in_virtual_time(scenario)

    assert after_two == {}
    assert rest_s == pytest.approx(SECOND_REST_S, abs=CLOCK_TOLERANCE_S)


def test_request_without_any_answer_keeps_the_pause_and_starts_no_rest(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        for _ in range(4):
            reservation = await schedule.reserve(["yahoo"], 60)
            await schedule.release(reservation, None)
        return await schedule.resting(), await seconds_until_free(schedule, "yahoo")

    (resting, waited_s), _ = run_in_virtual_time(scenario)

    assert resting == {}
    assert_waited(waited_s, PAUSE_AFTER_AN_ENGINE_S)


def test_used_up_allowance_takes_the_source_out_until_its_period_ends(state_path):
    sources = [Source("limited", "open", pause_s=1, allowance=Allowance(3, 100))]

    async def scenario():
        started = virtual_now()
        asked_at = []
        for _ in range(7):
            await ask(make_schedule(state_path, sources), "limited", seconds=1, wait_s=120)
            asked_at.append(virtual_now() - started - 1)
        return asked_at

    asked_at, _ = run_in_virtual_time(scenario)

    for actual_s, expected_s in zip(asked_at, [0, 2, 4, 100, 102, 104, 200], strict=True):
        assert_waited(actual_s, expected_s)


def test_new_schedule_on_the_same_file_keeps_the_pause_the_order_and_the_rest(state_path):
    async def scenario():
        before = make_schedule(state_path)
        await ask(before, "bing", failure=REFUSAL)
        await ask(before, "duckduckgo")
        last_request_ended_at = virtual_now()
        after = make_schedule(state_path)
        resting = await after.resting()
        asked_next = await ask(after, *ENGINES)
        await seconds_until_free(after, "duckduckgo")
        pause_s = virtual_now() - last_request_ended_at
        return resting, await before.resting(), asked_next, pause_s

    (resting, resting_before, asked_next, pause_s), _ = run_in_virtual_time(scenario)

    assert set(resting) == {"bing"}
    assert resting == resting_before
    assert asked_next == {"yahoo", "seznam"}
    assert_waited(pause_s, PAUSE_AFTER_AN_ENGINE_S)


@pytest.mark.parametrize(
    ("before", "last", "rest_s"),
    [
        (["HTTP error", "HTTP error"], "HTTP error", FIRST_REST_S),
        ([REFUSAL], REFUSAL, SECOND_REST_S),
    ],
    ids=["other failures", "refusals"],
)
def test_new_schedule_on_the_same_file_continues_the_counts(state_path, before, last, rest_s):
    async def scenario():
        await ask_repeatedly(make_schedule(state_path), "yahoo", *before)
        await asyncio.sleep(AFTER_THE_FIRST_REST_S)
        after = make_schedule(state_path)
        await ask(after, "yahoo", failure=last)
        return (await after.resting())["yahoo"] - virtual_now()

    last_rest_s, _ = run_in_virtual_time(scenario)

    assert last_rest_s == pytest.approx(rest_s, abs=CLOCK_TOLERANCE_S)


def test_two_schedules_on_one_file_never_hold_a_provider_together(state_path):
    held = []

    async def ask_three_times(schedule):
        for _ in range(3):
            reservation = await schedule.reserve(["duckduckgo", BROWSER.name], 600)
            started = virtual_now()
            await asyncio.sleep(4)
            held.append((started, virtual_now(), reservation.sources))
            await schedule.release(reservation, [])

    async def scenario():
        sources = make_sources(extra=[BROWSER])
        await asyncio.gather(
            *(ask_three_times(make_schedule(state_path, sources)) for _ in range(2))
        )

    run_in_virtual_time(scenario)

    held.sort()
    assert len(held) == 6
    for (_, ended, sources), (started, _, _) in pairwise(held):
        assert len(sources) == 1
        pause_s = BROWSER.pause_s if BROWSER.name in sources else PAUSE_AFTER_AN_ENGINE_S
        assert_waited(started - ended, pause_s)


def test_reservation_of_a_stopped_process_ends_by_itself(state_path):
    async def scenario():
        await make_schedule(state_path).reserve(["yahoo"], 0)
        return await seconds_until_free(make_schedule(state_path), "yahoo")

    waited_s, _ = run_in_virtual_time(scenario)

    assert waited_s >= RESERVATION_S - CLOCK_TOLERANCE_S
    assert waited_s <= RESERVATION_S + PAUSE_AFTER_AN_ENGINE_S + WAKE_UP_TOLERANCE_S


def test_source_reserved_for_a_cancelled_caller_is_free_after_its_pause(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        cancelled = asyncio.create_task(schedule.reserve(["yahoo"], 0))
        await asyncio.sleep(0)
        cancelled.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cancelled
        return await seconds_until_free(schedule, "yahoo")

    waited_s, _ = run_in_virtual_time(scenario)

    assert_waited(waited_s, PAUSE_AFTER_AN_ENGINE_S)


def test_request_that_outlasts_its_reservation_keeps_its_pause(state_path):
    async def scenario():
        slow, waiting = make_schedule(state_path), make_schedule(state_path)
        late = await slow.reserve(["yahoo"], 0)
        next_one = asyncio.create_task(waiting.reserve(["yahoo"], 120))
        await asyncio.sleep(RESERVATION_S + 1)
        await slow.release(late, [])
        ended_at = virtual_now()
        await next_one
        return virtual_now() - ended_at

    waited_s, _ = run_in_virtual_time(scenario)

    assert_waited(waited_s, PAUSE_AFTER_AN_ENGINE_S)


def test_release_after_the_reservation_expired_does_not_free_the_next_one(state_path):
    async def scenario():
        slow, next_one, third = (make_schedule(state_path) for _ in range(3))
        late = await slow.reserve(["yahoo"], 0)
        await asyncio.sleep(2 * RESERVATION_S)
        current = await next_one.reserve(["yahoo"], 0)
        await slow.release(late, [])
        await asyncio.sleep(AFTER_A_PAUSE_S)
        return current, await is_free(third, "yahoo")

    (current, free_during_the_current_request), _ = run_in_virtual_time(scenario)

    assert current is not None
    assert free_during_the_current_request is False


def slow_clock():
    time.sleep(0.002)
    return time.time()


def reserve_together(state_path, won_path, barrier, rounds):
    schedule = SourceSchedule(
        state_path,
        [Source("shared", "engine", pause_s=0)],
        rest_s=REST_S,
        reservation_s=RESERVATION_S,
        clock=slow_clock,
    )

    async def compete():
        won = []
        for _ in range(rounds):
            barrier.wait(timeout=30)
            reservation = await schedule.reserve(["shared"], 0)
            won.append(reservation is not None)
            barrier.wait(timeout=30)
            if reservation is not None:
                await schedule.release(reservation, [])
        return won

    won_path.write_text(json.dumps(asyncio.run(compete())), encoding="utf-8")


def test_one_of_two_processes_gets_a_provider_that_both_ask_for_at_once(tmp_path, state_path):
    rounds = 25
    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(2)
    won_paths = [tmp_path / f"won-{index}.json" for index in range(2)]
    processes = [
        context.Process(target=reserve_together, args=(str(state_path), path, barrier, rounds))
        for path in won_paths
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=60)

    assert [process.exitcode for process in processes] == [0, 0]
    first, second = (json.loads(path.read_text(encoding="utf-8")) for path in won_paths)
    assert [one + other for one, other in zip(first, second, strict=True)] == [1] * rounds


def damage_with_text(path):
    path.write_text("this is no database", encoding="utf-8")


def damage_the_second_half(path):
    content = path.read_bytes()
    middle = len(content) // 2
    path.write_bytes(content[:middle] + b"\xff" * (len(content) - middle))


def damage_the_schema(path):
    content = path.read_bytes()
    path.write_bytes(content[:100] + b"\xff" * (len(content) - 100))


def damage_a_name(path):
    path.write_bytes(path.read_bytes().replace(b"yahoo", b"\xff" * 5))


def remove_a_count(path):
    content = path.read_bytes()
    assert content.count(b"\x09\x08\x08\x08yahoo") == 1
    path.write_bytes(
        content.replace(b"\x09\x08\x08\x08yahoo", b"\x00\x08\x08\x08yahoo")
    )


def damage_the_table_definition(path):
    path.write_bytes(path.read_bytes().replace(b"STRICT", b"\xff" * 6))


def keep_an_older_table(path):
    path.unlink()
    with contextlib.closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE discovery_sources (name TEXT PRIMARY KEY)")


@pytest.mark.parametrize(
    "damage",
    [
        damage_with_text,
        damage_the_second_half,
        damage_the_schema,
        damage_a_name,
        damage_the_table_definition,
        remove_a_count,
        keep_an_older_table,
    ],
)
def test_unreadable_state_is_replaced_by_an_empty_one_with_a_warning(state_path, caplog, damage):
    async def scenario():
        await ask(make_schedule(state_path), "yahoo", failure=REFUSAL)
        damage(state_path)
        after = make_schedule(state_path)
        resting = await after.resting()
        await ask(after, "yahoo", failure=REFUSAL)
        return resting, set(await make_schedule(state_path).resting())

    (resting, resting_after_the_next_refusal), _ = run_in_virtual_time(scenario)

    assert resting == {}
    assert resting_after_the_next_refusal == {"yahoo"}
    assert [record.levelno for record in caplog.records] == [logging.WARNING]


def test_missing_folder_of_the_state_is_created(tmp_path, caplog):
    state_path = tmp_path / "new" / "folder" / "state.sqlite3"

    async def scenario():
        await ask(make_schedule(state_path), "yahoo", failure=REFUSAL)
        return set(await make_schedule(state_path).resting())

    resting, _ = run_in_virtual_time(scenario)

    assert resting == {"yahoo"}
    assert caplog.records == []


def in_a_folder_that_cannot_exist(tmp_path):
    (tmp_path / "file").write_text("", encoding="utf-8")
    return tmp_path / "file" / "state.sqlite3"


def in_a_read_only_file(tmp_path):
    state_path = tmp_path / "state.sqlite3"
    run_in_virtual_time(ask, make_schedule(state_path), "bing")
    os.chmod(state_path, stat.S_IREAD)
    if os.access(state_path, os.W_OK):
        pytest.skip("this user may write to read-only files")
    return state_path


@pytest.mark.parametrize("place", [in_a_folder_that_cannot_exist, in_a_read_only_file])
def test_state_that_cannot_be_written_still_paces_and_rests_with_a_warning(tmp_path, caplog, place):
    state_path = place(tmp_path)

    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo")
        waited_s = await seconds_until_free(schedule, "yahoo")
        await refuse(schedule, "seznam")
        return waited_s, set(await schedule.resting())

    (waited_s, resting), _ = run_in_virtual_time(scenario)

    assert_waited(waited_s, PAUSE_AFTER_AN_ENGINE_S)
    assert resting == {"seznam"}
    assert {record.levelno for record in caplog.records} == {logging.WARNING}


def _trace_sqlite_statements(monkeypatch):
    statements = []
    real_connect = sqlite3.connect

    def tracing_connect(*args, **kwargs):
        connection = real_connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(sqlite3, "connect", tracing_connect)
    return statements


def test_sqlite_initialization_and_quick_check_run_once_across_repeated_polls(
    state_path, monkeypatch
):
    statements = _trace_sqlite_statements(monkeypatch)

    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo")
        await schedule.resting()
        reservation = await schedule.reserve(["yahoo"], 60)
        assert reservation is not None
        await schedule.release(reservation, [])
        await schedule.resting()

    run_in_virtual_time(scenario)

    quick_checks = [sql for sql in statements if "PRAGMA quick_check(1)" in sql]
    create_tables = [sql for sql in statements if "CREATE TABLE IF NOT EXISTS" in sql]
    assert len(quick_checks) == 1
    assert len(create_tables) == 1


def test_same_instance_recovers_from_corruption_and_reinitializes(
    state_path, caplog, monkeypatch
):
    statements = _trace_sqlite_statements(monkeypatch)

    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo", failure=REFUSAL)
        damage_with_text(state_path)
        resting = await schedule.resting()
        await ask(schedule, "yahoo", failure=REFUSAL)
        return resting, set(await schedule.resting())

    (resting_after_damage, resting_after_recovery), _ = run_in_virtual_time(scenario)

    quick_checks = [sql for sql in statements if "PRAGMA quick_check(1)" in sql]
    assert resting_after_damage == {}
    assert resting_after_recovery == {"yahoo"}
    assert len(quick_checks) == 2
    assert [record.levelno for record in caplog.records] == [logging.WARNING]


def test_replaced_state_file_triggers_reinitialization_and_loads_new_state(
    tmp_path, state_path, monkeypatch
):
    statements = _trace_sqlite_statements(monkeypatch)
    replacement = tmp_path / "replacement.sqlite3"

    async def scenario():
        schedule = make_schedule(state_path)
        await ask(schedule, "yahoo")
        other = make_schedule(replacement)
        await ask(other, "seznam", failure=REFUSAL)
        os.replace(replacement, state_path)
        return set(await schedule.resting())

    resting, _ = run_in_virtual_time(scenario)

    quick_checks = [sql for sql in statements if "PRAGMA quick_check(1)" in sql]
    assert resting == {"seznam"}
    assert len(quick_checks) == 3


def test_reservation_waited_flag_distinguishes_immediate_from_delayed_reservations(state_path):
    async def scenario():
        schedule = make_schedule(state_path)
        immediate = await schedule.reserve(["yahoo"], 0)
        assert immediate is not None
        await schedule.release(immediate, [])
        delayed = await schedule.reserve(["yahoo"], 60)
        assert delayed is not None
        await schedule.release(delayed, [])
        return immediate.waited, delayed.waited

    (first_waited, second_waited), _ = run_in_virtual_time(scenario)

    assert first_waited is False
    assert second_waited is True


def test_abandoned_reservation_refunds_allowance_while_keeping_pause(state_path):
    sources = [Source("limited", "open", pause_s=1, allowance=Allowance(2, 100))]

    async def scenario():
        schedule = make_schedule(state_path, sources)
        abandoned = await schedule.reserve(["limited"], 0)
        assert abandoned is not None
        await schedule.release(abandoned, None, sent=False)
        paused_immediately = await is_free(schedule, "limited")
        await asyncio.sleep(1.1)
        await ask(schedule, "limited", seconds=1, wait_s=0)
        await asyncio.sleep(1.1)
        await ask(schedule, "limited", seconds=1, wait_s=0)
        await asyncio.sleep(1.1)
        exhausted = await is_free(schedule, "limited")
        return paused_immediately, exhausted

    (paused_immediately, exhausted), _ = run_in_virtual_time(scenario)

    assert paused_immediately is False
    assert exhausted is False


def test_dispatched_request_without_answer_consumes_allowance(state_path):
    sources = [Source("limited", "open", pause_s=1, allowance=Allowance(1, 100))]

    async def scenario():
        schedule = make_schedule(state_path, sources)
        reservation = await schedule.reserve(["limited"], 0)
        assert reservation is not None
        await schedule.release(reservation, None)
        await asyncio.sleep(2)
        return await is_free(schedule, "limited")

    free_after_pause, _ = run_in_virtual_time(scenario)

    assert free_after_pause is False


def test_partial_abandoned_release_refunds_only_released_source(state_path):
    sources = [
        Source("first", "open", pause_s=1, allowance=Allowance(1, 100)),
        Source("second", "open", pause_s=1, allowance=Allowance(1, 100)),
    ]

    async def scenario():
        schedule = make_schedule(state_path, sources)
        reservation = await schedule.reserve(["first", "second"], 0)
        assert reservation is not None
        assert set(reservation.sources) == {"first", "second"}
        from orchestrator.source_schedule import Reservation

        await schedule.release(Reservation(reservation.id, ("first",)), None, sent=False)
        await schedule.release(Reservation(reservation.id, ("second",)), [], sent=True)
        await asyncio.sleep(2)
        return await is_free(schedule, "first"), await is_free(schedule, "second")

    (first_free, second_free), _ = run_in_virtual_time(scenario)

    assert first_free is True
    assert second_free is False


def test_abandoned_release_after_period_rollover_or_expiry_does_not_corrupt_allowance(state_path):
    sources = [Source("limited", "open", pause_s=1, allowance=Allowance(1, 10))]

    async def scenario():
        schedule = make_schedule(state_path, sources)
        rollover = await schedule.reserve(["limited"], 0)
        assert rollover is not None
        await asyncio.sleep(15)
        await schedule.release(rollover, None, sent=False)
        await asyncio.sleep(2)
        fresh = await schedule.reserve(["limited"], 0)
        assert fresh is not None
        await schedule.release(fresh, [])
        await asyncio.sleep(2)
        after_fresh = await is_free(schedule, "limited")

        await asyncio.sleep(12)
        expired = await schedule.reserve(["limited"], 0)
        assert expired is not None
        await asyncio.sleep(2 * RESERVATION_S)
        current = await schedule.reserve(["limited"], 0)
        assert current is not None
        await schedule.release(expired, None, sent=False)
        await schedule.release(current, [])
        await asyncio.sleep(2)
        after_late_release = await is_free(schedule, "limited")
        return after_fresh, after_late_release

    (after_fresh, after_late_release), _ = run_in_virtual_time(scenario)

    assert after_fresh is False
    assert after_late_release is False
