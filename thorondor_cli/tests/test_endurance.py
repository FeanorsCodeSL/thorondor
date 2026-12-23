import itertools
import json
import shlex
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from orchestrator.models import (
    Citation,
    EngineContribution,
    Passage,
    RestingEngine,
    SearchResponse,
    SearchStats,
    UnresponsiveEngine,
)
from scripts.endurance import ANSWER_LIMIT_S, QUESTIONS, ask_agents_command, main
from thorondor_cli.mcp_proxy import ANSWER_MARGIN_S
from thorondor_contracts import DEFAULT_ADMISSION_WAIT_S, DEFAULT_SEARCH_ROUTE_DEADLINE_S

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "endurance.py"
FIRST_START = datetime(2026, 1, 5, 10, tzinfo=UTC)
HALF_AN_HOUR = timedelta(minutes=30)
FULL_PLAN = {"starts": 96, "interval_s": 1800, "burst_every": 12, "burst_size": 3}
SEARCHES = 112
AFTER_THE_RUN = FIRST_START + timedelta(hours=49)

FAKE_COMMAND = """
import json
import os
import socket
import sys
import time
from pathlib import Path

folder = Path(sys.argv[1])
script = json.loads((folder / "script.json").read_text())
behavior = script["behavior"]
session = folder / f"{os.getpid()}.session"


def reply(number, **outcome):
    print(json.dumps({"jsonrpc": "2.0", "id": number, **outcome}), flush=True)


def call_result(answer):
    text = {"type": "text", "text": json.dumps(answer)}
    return {"content": [text], "structuredContent": answer, "isError": "error" in answer}


if behavior == "dies_at_start":
    sys.exit("Traceback\\nError: no such container")
if script["port"]:
    connection = socket.create_connection(("127.0.0.1", script["port"]))
for line in sys.stdin:
    message = json.loads(line)
    with session.open("a") as received:
        received.write(line)
    if message["method"] == "initialize":
        if behavior == "talks_first":
            print("Welcome to the container")
            print(json.dumps(["not", "a", "message"]))
            print(json.dumps({"jsonrpc": "2.0", "method": "notifications/message"}))
            print(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}))
        reply(1, result={"protocolVersion": message["params"]["protocolVersion"]})
    if message["method"] == "tools/call":
        while len(list(folder.glob("*.session"))) < script["sessions"]:
            time.sleep(0.01)
        if behavior == "dies_when_asked":
            sys.exit(1)
        elif behavior == "refuses":
            reply(2, error={"code": -32603, "message": "Internal error"})
        elif behavior != "never_answers":
            reply(2, result=call_result(script["answer"]))
while behavior == "never_answers":
    time.sleep(1)
"""


class PowerCut(BaseException):
    pass


@dataclass
class FakeTime:
    current: datetime = FIRST_START
    power_cut_at: datetime | None = None

    def now(self) -> datetime:
        return self.current

    def sleep(self, seconds: float) -> None:
        assert seconds > 0
        self.current += timedelta(seconds=seconds)
        if self.power_cut_at is not None and self.current >= self.power_cut_at:
            self.current = self.power_cut_at
            raise PowerCut


@dataclass
class FakeAgents:
    time: FakeTime = field(default_factory=FakeTime)
    search_s: float = 0
    asked: list[str] = field(default_factory=list)
    on_question: Callable[[int], None] = lambda _: None

    def ask(self, _command: Sequence[str], question: str) -> dict:
        self.asked.append(question)
        self.on_question(len(self.asked))
        self.time.current += timedelta(seconds=self.search_s)
        return answered()


def answered(passages: int = 5, seconds: float = 10.0, **values: object) -> dict:
    return {"seconds": seconds, "passages": passages, "reason": None, **values}


def failed(error: str = "no answer") -> dict:
    return {"seconds": 1.0, "error": error}


def run(log: Path, agents: FakeAgents, *options: str) -> int:
    return main(
        ["run", "--log", str(log), "--command", "agents", *options],
        ask=agents.ask,
        now=agents.time.now,
        sleep=agents.time.sleep,
    )


def records(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()[1:]]


def summary(
    log: Path, capsys: pytest.CaptureFixture[str], now: datetime = AFTER_THE_RUN
) -> tuple[int, dict]:
    capsys.readouterr()
    code = main(["summary", str(log), "--json"], now=lambda: now)
    return code, json.loads(capsys.readouterr().out)


def stored_log(
    tmp_path: Path, outcomes: Sequence[dict | None], plan: Mapping[str, int] = FULL_PLAN
) -> Path:
    header = {"plan": {"first_start": FIRST_START.isoformat(), **plan}}
    lines = [
        {"search": number, **outcome}
        for number, outcome in enumerate(outcomes, 1)
        if outcome is not None
    ]
    log = tmp_path / "stored.jsonl"
    log.write_text("".join(f"{json.dumps(line)}\n" for line in [header, *lines]))
    return log


def search_answer(passages: int = 6) -> dict:
    return SearchResponse(
        query="q",
        passages=[
            Passage(text="x" * 100_000, score=1, token_count=1, citation_id=1)
            for _ in range(passages)
        ],
        citations=[
            Citation(id=1, url="https://one.example/a", title="One"),
            Citation(id=2, url="https://two.example/b", title="Two"),
        ],
        stats=SearchStats(
            reranked=True,
            discovery_status="degraded",
            engine_contributions=[EngineContribution(engine="yahoo", contribution_count=7)],
            unresponsive_engines=[UnresponsiveEngine(engine="seznam", reason="CAPTCHA")],
            resting_engines=[RestingEngine(engine="duckduckgo", rest_ends_at=FIRST_START)],
        ),
    ).model_dump(mode="json")


def fake_command(
    folder: Path,
    behavior: str = "answers",
    *,
    answer: object = None,
    sessions: int = 1,
    port: int | None = None,
) -> list[str]:
    program = folder / "fake_command.py"
    program.write_text(FAKE_COMMAND)
    script = {
        "behavior": behavior,
        "answer": search_answer() if answer is None else answer,
        "sessions": sessions,
        "port": port,
    }
    (folder / "script.json").write_text(json.dumps(script))
    return [sys.executable, "-I", "-S", str(program), str(folder)]


def sessions(folder: Path) -> list[list[dict]]:
    return [
        [json.loads(line) for line in path.read_text().splitlines()]
        for path in folder.glob("*.session")
    ]


def test_full_run_has_96_starts_whose_pace_does_not_drift_with_long_searches(tmp_path):
    log = tmp_path / "run.jsonl"

    assert run(log, FakeAgents(search_s=200)) == 0

    lines = records(log)
    starts = {
        number: list(group)
        for number, group in itertools.groupby(lines, lambda line: line["start"])
    }
    assert [line["search"] for line in lines[:11]] == list(range(1, 12))
    assert sorted(line["search"] for line in lines) == list(range(1, SEARCHES + 1))
    assert list(starts) == list(range(1, 97))
    assert [number for number, group in starts.items() if len(group) == 3] == [
        12, 24, 36, 48, 60, 72, 84, 96,
    ]
    assert {len(group) for group in starts.values()} == {1, 3}
    for number, group in starts.items():
        planned = FIRST_START + (number - 1) * HALF_AN_HOUR
        assert {datetime.fromisoformat(line["planned_at"]) for line in group} == {planned}
        assert min(datetime.fromisoformat(line["started_at"]) for line in group) == planned


def test_questions_rotate_evenly_and_differ_within_a_burst(tmp_path):
    log, agents = tmp_path / "run.jsonl", FakeAgents()

    run(log, agents)

    assert len(set(QUESTIONS)) == 10
    assert set(Counter(agents.asked).values()) == {11, 12}
    assert set(agents.asked) == set(QUESTIONS)
    by_start = {}
    for line in records(log):
        by_start.setdefault(line["start"], []).append(line["question"])
    assert all(len(set(questions)) == len(questions) for questions in by_start.values())


def test_finished_search_is_in_the_log_while_another_of_its_burst_is_open(tmp_path):
    log = tmp_path / "run.jsonl"
    burst = threading.Barrier(3)
    seen = []

    def on_question(asked: int) -> None:
        burst.wait(timeout=10)
        if asked == 3:
            ends_at = time.monotonic() + 10
            while len(log.read_text().splitlines()) < 3 and time.monotonic() < ends_at:
                time.sleep(0.005)
            seen.extend(records(log))

    run(log, FakeAgents(on_question=on_question), "--trial")

    assert len(seen) == 2
    assert len(records(log)) == 3


def test_resumed_run_keeps_the_plan_and_misses_only_what_passed(tmp_path, capsys):
    log = tmp_path / "run.jsonl"
    before = FakeAgents(FakeTime(power_cut_at=FIRST_START + timedelta(hours=3, minutes=10)))
    with pytest.raises(PowerCut):
        run(log, before)
    after = FakeAgents(FakeTime(FIRST_START + timedelta(hours=5, minutes=40)))

    assert run(log, after, "--resume") == 0

    lines = records(log)
    assert [line["start"] for line in lines[:7]] == [1, 2, 3, 4, 5, 6, 7]
    assert [line["start"] for line in lines[7:10]] == [13, 14, 15]
    assert lines[7]["planned_at"] == (FIRST_START + timedelta(hours=6)).isoformat()
    assert len({line["search"] for line in lines}) == len(lines)
    code, result = summary(log, capsys)
    assert (code, result["answered"], result["missed"]) == (1, 105, 7)


def test_search_that_was_open_when_the_run_died_is_not_asked_again(tmp_path, capsys):
    log = tmp_path / "run.jsonl"

    def dies(asked: int) -> None:
        if asked == 2:
            raise PowerCut

    before = FakeAgents(on_question=dies)
    with pytest.raises(PowerCut):
        run(log, before)
    after = FakeAgents(FakeTime(before.time.current + timedelta(seconds=5)))
    run(log, after, "--resume")

    assert before.asked == [QUESTIONS[0], QUESTIONS[1]]
    assert after.asked[0] == QUESTIONS[2]
    assert (before.asked + after.asked)[:3] == list(QUESTIONS[:3])
    assert summary(log, capsys)[1]["missed"] == 1


def test_run_that_was_held_up_skips_the_starts_that_passed_meanwhile(tmp_path):
    log = tmp_path / "run.jsonl"
    agents = FakeAgents()

    def held_up(asked: int) -> None:
        if asked == 2:
            agents.time.current += timedelta(hours=2, minutes=10)

    agents.on_question = held_up
    run(log, agents)

    assert [line["start"] for line in records(log)[:4]] == [1, 2, 7, 8]


def test_resume_after_a_half_written_line_starts_a_new_line(tmp_path, capsys):
    log = tmp_path / "run.jsonl"
    before = FakeAgents(FakeTime(power_cut_at=FIRST_START + timedelta(hours=1, minutes=10)))
    with pytest.raises(PowerCut):
        run(log, before)
    log.write_bytes(log.read_bytes()[:-20])

    run(log, FakeAgents(FakeTime(before.time.current)), "--resume")

    code, result = summary(log, capsys)
    assert code == 0
    assert (result["answered"], result["missed"], result["damaged_lines"]) == (111, 1, 1)


def test_second_run_on_a_log_in_use_is_refused(tmp_path, capsys):
    log, second = tmp_path / "run.jsonl", FakeAgents()
    codes = []

    def start_second_run(asked: int) -> None:
        if asked == 1:
            codes.append(run(log, second, "--resume"))

    assert run(log, FakeAgents(on_question=start_second_run)) == 0
    assert codes == [2]
    assert second.asked == []
    assert "another run" in capsys.readouterr().err
    assert len(records(log)) == SEARCHES


@pytest.mark.parametrize(
    ("content", "options", "reason"),
    [
        ("{}\n", (), "exists"),
        (None, ("--resume",), "No such file"),
        ('{"plan": {"first_st', ("--resume",), "no plan"),
    ],
)
def test_run_without_a_usable_log_asks_nothing_and_keeps_the_file(
    tmp_path, capsys, content, options, reason
):
    log, agents = tmp_path / "run.jsonl", FakeAgents()
    if content is not None:
        log.write_text(content, newline="")

    assert run(log, agents, *options) == 2

    assert agents.asked == []
    assert reason in capsys.readouterr().err
    assert (log.read_text() if log.exists() else None) == content


def test_trial_asks_one_burst_through_three_commands_without_any_package(tmp_path, capsys):
    log = tmp_path / "trial.jsonl"
    command = fake_command(tmp_path, sessions=3)

    finished = subprocess.run(
        [sys.executable, "-I", "-S", str(SCRIPT), "run", "--trial"]
        + ["--log", str(log), "--command", shlex.join(command)],
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert (finished.returncode, finished.stderr) == (0, "")
    lines = sorted(records(log), key=lambda line: line["search"])
    assert [(line["search"], line["start"], line["question"]) for line in lines] == [
        (1, 1, 1), (2, 1, 2), (3, 1, 3),
    ]
    assert 0 <= lines[0].pop("seconds") < 30
    del lines[0]["planned_at"], lines[0]["started_at"]
    assert lines[0] == {
        "search": 1,
        "start": 1,
        "question": 1,
        "passages": 6,
        "cited_urls": ["https://one.example/a", "https://two.example/b"],
        "reason": None,
        "discovery_status": "degraded",
        "reranked": True,
        "embedding_degraded": False,
        "engine_contributions": [{"engine": "yahoo", "contribution_count": 7}],
        "unresponsive_engines": [{"engine": "seznam", "reason": "CAPTCHA"}],
        "resting_engines": [
            {"engine": "duckduckgo", "rest_ends_at": FIRST_START.isoformat().replace("+00:00", "Z")}
        ],
    }
    asked = sessions(tmp_path)
    assert [[message["method"] for message in session] for session in asked] == [
        ["initialize", "notifications/initialized", "tools/call"]
    ] * 3
    assert "id" not in asked[0][1]
    assert sorted(session[2]["params"]["arguments"]["query"] for session in asked) == sorted(
        QUESTIONS[:3]
    )
    assert {tuple(session[2]["params"]["arguments"]) for session in asked} == {("query",)}
    assert {session[2]["params"]["name"] for session in asked} == {"web_search"}
    code, result = summary(log, capsys, datetime.now(UTC))
    assert (code, result["planned"], result["answered"]) == (1, 3, 3)
    main(["summary", str(log)])
    assert "A trial of 3 searches cannot meet the bar" in capsys.readouterr().out


def test_text_and_other_messages_before_the_answer_are_ignored(tmp_path):
    answer = ask_agents_command(fake_command(tmp_path, "talks_first"), "a question")

    assert answer["passages"] == 6


@pytest.mark.parametrize(
    ("behavior", "answer", "error"),
    [
        ("dies_at_start", None, "the command ended without an answer: Error: no such container"),
        ("dies_when_asked", None, "the command ended without an answer"),
        ("refuses", None, "code: -32603, message: Internal error"),
        (
            "answers",
            {"error": "thorondor_unreachable", "detail": "ConnectError"},
            "error: thorondor_unreachable, detail: ConnectError",
        ),
        ("answers", {"passages": []}, "KeyError: 'stats'"),
    ],
)
def test_search_without_a_usable_answer_says_why(tmp_path, behavior, answer, error):
    result = ask_agents_command(fake_command(tmp_path, behavior, answer=answer), "a question")

    assert result.pop("seconds") >= 0
    assert result == {"error": error}


def test_command_that_never_answers_fails_at_the_limit_and_is_stopped(tmp_path):
    ticks = itertools.count(0, 100)

    def clock() -> float:
        is_asked = any(len(session) == 3 for session in sessions(tmp_path))
        return next(ticks) if is_asked else 0

    with socket.create_server(("127.0.0.1", 0)) as listener:
        listener.settimeout(10)
        command = fake_command(tmp_path, "never_answers", port=listener.getsockname()[1])

        result = ask_agents_command(command, "a question", clock)

        connection, _ = listener.accept()
        with connection, suppress(ConnectionResetError):
            connection.settimeout(10)
            assert connection.recv(1) == b""
    assert result["error"] == f"no answer within {ANSWER_LIMIT_S} seconds"
    assert result["seconds"] >= ANSWER_LIMIT_S


def test_command_of_another_user_that_cannot_be_killed_ends_with_its_input(
    tmp_path, monkeypatch
):
    def refuse(_process: subprocess.Popen) -> None:
        raise PermissionError

    monkeypatch.setattr(subprocess.Popen, "kill", refuse)
    with socket.create_server(("127.0.0.1", 0)) as listener:
        listener.settimeout(10)
        command = fake_command(tmp_path, port=listener.getsockname()[1])

        assert ask_agents_command(command, "a question")["passages"] == 6

        connection, _ = listener.accept()
        with connection, suppress(ConnectionResetError):
            connection.settimeout(10)
            assert connection.recv(1) == b""


def test_time_of_a_search_leaves_out_the_start_of_the_command(tmp_path):
    def clock() -> float:
        return 100 if any(sessions(tmp_path)) else 0

    assert ask_agents_command(fake_command(tmp_path), "a question", clock)["seconds"] == 0


def test_limit_of_a_search_is_longer_than_the_wait_of_the_relay():
    relay_s = DEFAULT_SEARCH_ROUTE_DEADLINE_S + DEFAULT_ADMISSION_WAIT_S + ANSWER_MARGIN_S

    assert relay_s < ANSWER_LIMIT_S < HALF_AN_HOUR.total_seconds()


def test_run_with_a_command_that_does_not_start_goes_on_to_the_end(tmp_path, capsys):
    log, fake_time = tmp_path / "run.jsonl", FakeTime()

    code = main(
        ["run", "--log", str(log), "--command", "no-such-command-anywhere --flag"],
        now=fake_time.now,
        sleep=fake_time.sleep,
    )

    assert code == 0
    code, result = summary(log, capsys)
    assert (code, result["failed"], result["missed"]) == (1, SEARCHES, 0)
    assert [count for reason, count in result["reasons"].items() if "FileNotFound" in reason] == [
        SEARCHES
    ]


def test_summary_counts_every_kind_of_search_of_a_stored_log(tmp_path, capsys):
    engines = [
        {"engine": "yahoo", "contribution_count": 7},
        {"engine": "mwmbl", "contribution_count": 2},
    ]
    refusal = [{"engine": "seznam", "reason": "CAPTCHA"}]
    log = stored_log(
        tmp_path,
        [
            answered(8, 9.5, engine_contributions=engines, unresponsive_engines=refusal),
            answered(5, 12.5, engine_contributions=engines[:1], unresponsive_engines=refusal),
            answered(4, 30.0, reason="partial"),
            answered(0, 2.0, reason="no_results_from_discovery"),
            failed("error: thorondor_unreachable"),
            None,
        ],
        {"starts": 4, "interval_s": 1800, "burst_every": 4, "burst_size": 3},
    )

    code, result = summary(log, capsys)

    questions = result.pop("questions")
    assert [question["question"] for question in questions] == list(QUESTIONS)
    assert [(question["answered"], question["settled"]) for question in questions[:7]] == [
        (1, 1), (1, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 0),
    ]
    assert code == 1
    assert result == {
        "verdict": "failed",
        "rollback_advised": None,
        "planned": 6,
        "answered": 2,
        "answered_with_fewer": 1,
        "empty": 1,
        "failed": 1,
        "missed": 1,
        "ahead": 0,
        "share": 0.333,
        "median_s": 12.5,
        "longest_s": 30.0,
        "reasons": {
            "partial": 1,
            "no_results_from_discovery": 1,
            "error: thorondor_unreachable": 1,
        },
        "engine_refusals": {"seznam: CAPTCHA": 2},
        "engine_results": {"yahoo": 14, "mwmbl": 2},
        "damaged_lines": 0,
    }


@pytest.mark.parametrize(
    ("outcomes", "code", "verdict"),
    [
        ([answered()] * 107 + [answered(4)] * 5, 0, "passed"),
        ([answered()] * 107 + [None] * 5, 0, "passed"),
        ([answered()] * 106 + [answered(4)] * 6, 1, "failed"),
        ([answered()] * 106 + [answered(0)] * 6, 1, "failed"),
        ([answered()] * 106 + [failed()] * 6, 1, "failed"),
        ([answered()] * 106 + [None] * 6, 1, "failed"),
        ([answered(seconds=15.0)] * 112, 0, "passed"),
        ([answered(seconds=15.1)] * 112, 1, "failed"),
        ([answered(seconds=3.0)] * 56 + [answered(seconds=90.0)] * 56, 1, "failed"),
        ([answered(seconds=3.0)] * 57 + [answered(seconds=90.0)] * 55, 0, "passed"),
    ],
)
def test_bar_needs_107_answers_and_a_median_of_15_seconds(
    tmp_path, capsys, outcomes, code, verdict
):
    observed, result = summary(stored_log(tmp_path, outcomes), capsys)

    assert (observed, result["verdict"]) == (code, verdict)


def during_start(number: int) -> datetime:
    return FIRST_START + (number - 1) * HALF_AN_HOUR + timedelta(minutes=10)


@pytest.mark.parametrize(
    ("start", "outcomes", "code"),
    [
        (36, [answered()] * 37 + [failed()] * 5, 3),
        (36, [answered()] * 36 + [failed()] * 6, 1),
        (36, [answered()] * 36 + [None] * 6, 1),
        (36, [answered(seconds=90.0)] * 42, 3),
        (49, [answered(seconds=90.0)] * 57, 1),
    ],
)
def test_unfinished_run_has_failed_only_when_the_bar_is_out_of_reach(
    tmp_path, capsys, start, outcomes, code
):
    log = stored_log(tmp_path, outcomes)

    observed, result = summary(log, capsys, during_start(start))

    assert (observed, result["verdict"]) == (code, {1: "failed", 3: "running"}[code])
    assert result["ahead"] == SEARCHES - len(outcomes)


@pytest.mark.parametrize(
    ("waited_s", "missed"), [(0, 0), (ANSWER_LIMIT_S - 1, 0), (ANSWER_LIMIT_S + 1, 1)]
)
def test_search_without_a_line_is_missed_once_its_time_has_passed(
    tmp_path, capsys, waited_s, missed
):
    log = stored_log(tmp_path, [])

    code, result = summary(log, capsys, FIRST_START + timedelta(seconds=waited_s))

    assert (code, result["missed"], result["ahead"]) == (3, missed, SEARCHES - missed)


@pytest.mark.parametrize(
    ("start", "outcomes", "advised"),
    [
        (17, [failed()] * 19, None),
        (18, [answered()] * 16 + [failed()] * 4, None),
        (18, [answered()] * 15 + [answered(4)] * 5, {"answered": 15, "asked": 20}),
        (18, [answered()] * 15 + [None] * 5, {"answered": 15, "asked": 20}),
        (96, [answered()] * 80 + [failed()] * 20 + [answered()] * 12, None),
        (
            96,
            [answered()] * 79 + [failed()] * 21 + [answered()] * 12,
            {"answered": 79, "asked": 99},
        ),
        (96, [failed()] * 5 + [answered()] * 107, {"answered": 15, "asked": 20}),
    ],
)
def test_rollback_is_advised_below_80_of_100_from_the_20th_search_on(
    tmp_path, capsys, start, outcomes, advised
):
    log = stored_log(tmp_path, outcomes)

    assert summary(log, capsys, during_start(start))[1]["rollback_advised"] == advised
    main(["summary", str(log)], now=lambda: during_start(start))
    assert ("rollback advised" in capsys.readouterr().out) == (advised is not None)


def test_damaged_and_repeated_lines_count_once_at_most(tmp_path, capsys):
    log = stored_log(tmp_path, [answered(seconds=1.0)] * 111)
    with log.open("ab") as lines:
        lines.write(b'\n{"search": 1, "seconds": 9, "passages": 0}\n')
        lines.write(b'5\n\x00\x00\x00\n\xff\xfe{\n{"seconds": 3}\n{"search": 112, "seco')

    code, result = summary(log, capsys)

    assert (code, result["answered"], result["missed"]) == (0, 111, 1)
    assert (result["longest_s"], result["damaged_lines"]) == (1.0, 5)


def test_summary_for_a_person_shows_the_counts_and_the_times(tmp_path, capsys):
    engines = [{"engine": "yahoo", "contribution_count": 3}]
    log = stored_log(
        tmp_path,
        [answered(seconds=12.5, engine_contributions=engines)] * 110
        + [failed("no answer within 240 seconds"), None],
    )

    assert main(["summary", str(log)], now=lambda: AFTER_THE_RUN) == 0

    text = " ".join(capsys.readouterr().out.split())
    for expected in (
        "passed",
        "planned 112",
        "answered 110",
        "failed 1",
        "missed 1",
        "98.2 %",
        "median 12.5 s",
        "1 no answer within 240 seconds",
        "330 yahoo",
        QUESTIONS[8],
    ):
        assert expected in text


@pytest.mark.parametrize("content", [None, "", "not a log\n"])
def test_summary_without_a_log_says_so(tmp_path, capsys, content):
    log = tmp_path / "run.jsonl"
    if content is not None:
        log.write_text(content)

    assert main(["summary", str(log)]) == 2
    assert capsys.readouterr().err
