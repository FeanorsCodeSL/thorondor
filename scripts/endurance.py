from __future__ import annotations

import argparse
import itertools
import json
import os
import shlex
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing, suppress
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from queue import Empty, Queue
from typing import Any, BinaryIO


Ask = Callable[[Sequence[str], str], dict[str, object]]
Now = Callable[[], datetime]
Sleep = Callable[[float], None]

QUESTIONS = (
    "PostgreSQL 18 asynchronous I/O performance benchmarks",
    "how does Raft leader election avoid split votes",
    "Playwright vs Selenium flaky tests",
    "python asyncio cancel task group",
    "difference between zfs snapshot and clone",
    "how to renew a Spanish passport from abroad",
    "best time to visit Kyoto for autumn leaves",
    "how do heat pumps work in cold climates",
    "recetas tradicionales de cocido madrileño",
    "horario del museo del Prado",
)
RUN_HOURS = 48
START_INTERVAL_S = 30 * 60
STARTS = RUN_HOURS * 3600 // START_INTERVAL_S
BURST_EVERY = 12
BURST_SIZE = 3

ANSWER_LIMIT_S = 240
ANSWER_POLL_S = 0.05
LONGEST_SLEEP_S = 60
PROTOCOL_VERSION = "2025-11-25"
RECORDED_STATS = (
    "reason",
    "discovery_status",
    "reranked",
    "embedding_degraded",
    "engine_contributions",
    "unresponsive_engines",
    "resting_engines",
)

ENOUGH_PASSAGES = 5
REQUIRED_ANSWERS = 107
LONGEST_MEDIAN_S = 15
ROLLBACK_BELOW_PERCENT = 80
ROLLBACK_AFTER_SEARCHES = 20

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_UNUSABLE = 2
EXIT_RUNNING = 3
EXIT_CODES = {"passed": EXIT_PASSED, "failed": EXIT_FAILED, "running": EXIT_RUNNING}

WINDOWS_LOCK_OFFSET = 2**40


class UnusableLog(Exception):
    pass


class SearchFailed(Exception):
    pass


@dataclass(frozen=True)
class Search:
    number: int
    start: int
    question: int
    planned_at: datetime


@dataclass(frozen=True)
class Plan:
    first_start: datetime
    starts: int = STARTS
    interval_s: int = START_INTERVAL_S
    burst_every: int = BURST_EVERY
    burst_size: int = BURST_SIZE

    def searches_by_start(self) -> list[list[Search]]:
        numbers = itertools.count(1)
        return [
            [
                self._search(next(numbers), start)
                for _ in range(1 if start % self.burst_every else self.burst_size)
            ]
            for start in range(1, self.starts + 1)
        ]

    def _search(self, number: int, start: int) -> Search:
        planned_at = self.first_start + timedelta(seconds=(start - 1) * self.interval_s)
        return Search(number, start, (number - 1) % len(QUESTIONS) + 1, planned_at)


@dataclass(frozen=True)
class StoredRun:
    plan: Plan
    records: Mapping[int, dict[str, Any]]
    damaged_lines: int


def _described(values: Mapping[str, object]) -> str:
    return ", ".join(f"{name}: {value}" for name, value in values.items())


def _message(line: bytes) -> dict[str, Any]:
    try:
        message = json.loads(line)
    except ValueError:
        return {}
    return message if isinstance(message, dict) else {}


class AgentSession:
    def __init__(
        self,
        command: Sequence[str],
        errors: BinaryIO,
        ends_at: float,
        clock: Callable[[], float],
    ) -> None:
        self._errors = errors
        self._ends_at = ends_at
        self._clock = clock
        self._lines: Queue[bytes | None] = Queue()
        self._process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors
        )
        threading.Thread(target=self._read, daemon=True).start()

    def request(self, number: int, method: str, params: dict[str, object]) -> dict[str, Any]:
        self._send({"id": number, "method": method, "params": params})
        while (line := self._next_line()) is not None:
            message = _message(line)
            if message.get("id") != number or "method" in message:
                continue
            if "error" in message:
                raise SearchFailed(_described(message["error"]))
            return message["result"]
        reason = self._last_error()
        raise SearchFailed(
            "the command ended without an answer" + (f": {reason}" if reason else "")
        )

    def notify(self, method: str) -> None:
        self._send({"method": method})

    def close(self) -> None:
        with suppress(OSError):
            self._process.stdin.close()
        with suppress(OSError):
            self._process.kill()

    def _send(self, message: dict[str, object]) -> None:
        with suppress(OSError):
            self._process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
            self._process.stdin.flush()

    def _read(self) -> None:
        with self._process.stdout as output:
            for line in output:
                self._lines.put(line)
        self._process.wait()
        self._lines.put(None)

    def _next_line(self) -> bytes | None:
        while self._clock() < self._ends_at:
            with suppress(Empty):
                return self._lines.get(timeout=ANSWER_POLL_S)
        raise SearchFailed(f"no answer within {ANSWER_LIMIT_S} seconds")

    def _last_error(self) -> str:
        self._errors.seek(0)
        lines = self._errors.read().decode(errors="replace").split("\n")
        return next((line.strip()[:200] for line in reversed(lines) if line.strip()), "")


def _evidence(result: dict[str, Any]) -> dict[str, object]:
    answer = result["structuredContent"]
    if "error" in answer:
        raise SearchFailed(_described(answer))
    stats = answer["stats"]
    return {
        "passages": len(answer["passages"]),
        "cited_urls": [citation["url"] for citation in answer["citations"]],
        **{name: stats.get(name) for name in RECORDED_STATS},
    }


def ask_agents_command(
    command: Sequence[str], question: str, clock: Callable[[], float] = time.monotonic
) -> dict[str, object]:
    began = clock()

    def seconds() -> float:
        return round(clock() - began, 3)

    try:
        with (
            tempfile.TemporaryFile() as errors,
            closing(AgentSession(command, errors, began + ANSWER_LIMIT_S, clock)) as session,
        ):
            session.request(
                1,
                "initialize",
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "thorondor-endurance", "version": "1"},
                },
            )
            session.notify("notifications/initialized")
            began = clock()
            result = session.request(
                2, "tools/call", {"name": "web_search", "arguments": {"query": question}}
            )
            return {"seconds": seconds(), **_evidence(result)}
    except SearchFailed as failure:
        return {"seconds": seconds(), "error": str(failure)}
    except Exception as error:
        return {"seconds": seconds(), "error": f"{type(error).__name__}: {error}"}


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _lock(log: BinaryIO) -> None:
    try:
        if os.name == "nt":
            import msvcrt

            log.seek(WINDOWS_LOCK_OFFSET)
            msvcrt.locking(log.fileno(), msvcrt.LK_NBLCK, 1)
            log.seek(0)
        else:
            import fcntl

            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        raise UnusableLog("another run writes this log") from error


def _append(log: BinaryIO, entry: dict[str, object]) -> None:
    log.write(json.dumps(entry).encode() + b"\n")
    log.flush()
    os.fsync(log.fileno())


def read_run(content: bytes) -> StoredRun:
    header, *lines = content.split(b"\n")
    try:
        values = json.loads(header)["plan"]
        first_start = datetime.fromisoformat(values["first_start"])
        plan = Plan(**{**values, "first_start": first_start})
    except (ValueError, KeyError, TypeError) as error:
        raise UnusableLog("the log has no plan in its first line") from error
    records: dict[int, dict[str, Any]] = {}
    damaged_lines = 0
    for line in filter(None, lines):
        try:
            record = json.loads(line)
            records.setdefault(record["search"], record)
        except (ValueError, KeyError, TypeError):
            damaged_lines += 1
    return StoredRun(plan, records, damaged_lines)


def _record(
    search: Search, command: Sequence[str], ask: Ask, now: Now
) -> dict[str, object]:
    return {
        "search": search.number,
        "start": search.start,
        "question": search.question,
        "planned_at": search.planned_at.isoformat(),
        "started_at": now().isoformat(),
        **ask(command, QUESTIONS[search.question - 1]),
    }


def run_plan(
    plan: Plan,
    log: BinaryIO,
    command: Sequence[str],
    ready_at: datetime,
    *,
    ask: Ask,
    now: Now,
    sleep: Sleep,
) -> None:
    with ThreadPoolExecutor(plan.burst_size) as threads:
        for searches in plan.searches_by_start():
            planned_at = searches[0].planned_at
            if planned_at < ready_at:
                continue
            while (remaining_s := (planned_at - now()).total_seconds()) > 0:
                sleep(min(remaining_s, LONGEST_SLEEP_S))
            asked = [threads.submit(_record, search, command, ask, now) for search in searches]
            for finished in as_completed(asked):
                _append(log, finished.result())
            ready_at = now()


def run(options: argparse.Namespace, *, ask: Ask, now: Now, sleep: Sleep) -> None:
    with options.log.open("r+b" if options.resume else "xb") as log:
        _lock(log)
        ready_at = now()
        if options.resume:
            content = log.read()
            plan = read_run(content).plan
            if not content.endswith(b"\n"):
                log.write(b"\n")
        else:
            plan = Plan(ready_at, starts=1, burst_every=1) if options.trial else Plan(ready_at)
            _append(log, {"plan": {**asdict(plan), "first_start": ready_at.isoformat()}})
        last_start = plan.searches_by_start()[-1][0].planned_at
        print(f"Asking until {last_start:%Y-%m-%d %H:%M} UTC, log {options.log}", flush=True)
        run_plan(plan, log, options.command, ready_at, ask=ask, now=now, sleep=sleep)


def _outcome(search: Search, record: Mapping[str, object] | None, now: datetime) -> str:
    if record is None:
        given_up_at = search.planned_at + timedelta(seconds=ANSWER_LIMIT_S)
        return "missed" if now > given_up_at else "ahead"
    passages = record.get("passages")
    if passages is None:
        return "failed"
    if passages >= ENOUGH_PASSAGES:
        return "answered"
    return "answered_with_fewer" if passages else "empty"


def _rollback_advice(settled: Iterable[str]) -> dict[str, int] | None:
    answered = 0
    for asked, outcome in enumerate(settled, 1):
        answered += outcome == "answered"
        if asked >= ROLLBACK_AFTER_SEARCHES and 100 * answered < ROLLBACK_BELOW_PERCENT * asked:
            return {"answered": answered, "asked": asked}
    return None


def _verdict(answered: int, ahead: int, answer_seconds: Sequence[float]) -> str:
    is_in_reach = (
        answered + ahead >= REQUIRED_ANSWERS
        and statistics.median([*answer_seconds, *[0] * ahead]) <= LONGEST_MEDIAN_S
    )
    if not is_in_reach:
        return "failed"
    return "running" if ahead else "passed"


def summarize(stored: StoredRun, now: datetime) -> dict[str, Any]:
    searches = list(itertools.chain.from_iterable(stored.plan.searches_by_start()))
    outcomes = {
        search: _outcome(search, stored.records.get(search.number), now) for search in searches
    }
    counts = Counter(outcomes.values())
    settled = {search: outcome for search, outcome in outcomes.items() if outcome != "ahead"}
    records = [
        stored.records[search.number] for search in settled if search.number in stored.records
    ]
    answer_seconds = [record["seconds"] for record in records if record.get("passages")]
    reasons = Counter(
        reason for record in records if (reason := record.get("error") or record.get("reason"))
    )
    refusals = Counter(
        f"{refusal['engine']}: {refusal['reason']}"
        for record in records
        for refusal in record.get("unresponsive_engines") or ()
    )
    engine_results: Counter[str] = Counter()
    for record in records:
        for contribution in record.get("engine_contributions") or ():
            engine_results[contribution["engine"]] += contribution["contribution_count"]
    return {
        "verdict": _verdict(counts["answered"], counts["ahead"], answer_seconds),
        "rollback_advised": _rollback_advice(settled.values()),
        "planned": len(searches),
        **{
            name: counts[name]
            for name in ("answered", "answered_with_fewer", "empty", "failed", "missed", "ahead")
        },
        "share": round(counts["answered"] / len(settled), 3) if settled else None,
        "median_s": round(statistics.median(answer_seconds), 3) if answer_seconds else None,
        "longest_s": max(answer_seconds, default=None),
        "reasons": dict(reasons.most_common()),
        "engine_refusals": dict(refusals.most_common()),
        "engine_results": dict(engine_results.most_common()),
        "questions": [
            {
                "question": question,
                "answered": sum(
                    search.question == number and outcome == "answered"
                    for search, outcome in settled.items()
                ),
                "settled": sum(search.question == number for search in settled),
            }
            for number, question in enumerate(QUESTIONS, 1)
        ],
        "damaged_lines": stored.damaged_lines,
    }


def table(summary: Mapping[str, object]) -> str:
    lines = [f"Endurance check: {summary['verdict']}"]
    if advice := summary["rollback_advised"]:
        lines.append(
            f"rollback advised: only {advice['answered']} of the first {advice['asked']} searches "
            f"were answered, fewer than {ROLLBACK_BELOW_PERCENT} of 100"
        )
    if summary["planned"] < REQUIRED_ANSWERS:
        lines.append(f"A trial of {summary['planned']} searches cannot meet the bar")
    share, median, longest = (summary[name] for name in ("share", "median_s", "longest_s"))
    figures = {
        "planned": summary["planned"],
        "answered": summary["answered"],
        "answered with fewer": summary["answered_with_fewer"],
        "empty": summary["empty"],
        "failed": summary["failed"],
        "missed": summary["missed"],
        "ahead": summary["ahead"],
        "share answered": "-" if share is None else f"{share:.1%}".replace("%", " %"),
        "median": "-" if median is None else f"{median:.1f} s",
        "longest": "-" if longest is None else f"{longest:.1f} s",
        "damaged lines": summary["damaged_lines"],
    }
    lines += ["", *(f"{name:<20} {value:>8}" for name, value in figures.items())]
    lines += [
        "",
        f"The bar: at least {REQUIRED_ANSWERS} searches answered with {ENOUGH_PASSAGES} or more "
        f"passages, and a median of at most {LONGEST_MEDIAN_S} s",
    ]
    for title, name in (
        ("Reasons", "reasons"),
        ("Engine refusals", "engine_refusals"),
        ("Results per engine", "engine_results"),
    ):
        if summary[name]:
            lines += ["", title, *(f"{count:>6}  {key}" for key, count in summary[name].items())]
    lines += ["", "Answered per question"]
    lines += [
        f"{question['answered']:>3} of {question['settled']:>2}  {question['question']}"
        for question in summary["questions"]
    ]
    return "\n".join(lines)


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=f"Ask Thorondor {len(QUESTIONS)} fixed questions for {RUN_HOURS} hours."
    )
    commands = parser.add_subparsers(dest="action", required=True)
    run_command = commands.add_parser("run", help="ask the searches of the plan and log each one")
    run_command.add_argument("--log", type=Path, required=True)
    run_command.add_argument(
        "--command",
        type=shlex.split,
        required=True,
        help="the command that starts the MCP server of the agents, in one argument",
    )
    kind = run_command.add_mutually_exclusive_group()
    kind.add_argument("--resume", action="store_true", help="go on with the plan of the log")
    kind.add_argument("--trial", action="store_true", help="ask one burst now, and nothing more")
    summary_command = commands.add_parser("summary", help="count what a log holds")
    summary_command.add_argument("log", type=Path)
    summary_command.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    ask: Ask = ask_agents_command,
    now: Now = _utc_now,
    sleep: Sleep = time.sleep,
) -> int:
    options = _arguments(argv)
    try:
        if options.action == "run":
            run(options, ask=ask, now=now, sleep=sleep)
            return EXIT_PASSED
        summary = summarize(read_run(options.log.read_bytes()), now())
    except (UnusableLog, OSError) as error:
        print(f"{options.log}: {error}", file=sys.stderr)
        return EXIT_UNUSABLE
    print(json.dumps(summary, indent=2) if options.json else table(summary))
    return EXIT_CODES[summary["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
