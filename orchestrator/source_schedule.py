import asyncio
import logging
import random
import sqlite3
import threading
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from contextlib import closing
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Literal

from .types import DiscoveryEngineFailure

type SourceGroup = Literal["open", "engine", "code", "science", "backup"]

HOUR_S = 3600
DAY_S = 24 * HOUR_S
OPEN_SOURCE_PAUSE_S = 1
ENGINE_MAX_JITTER_S = 4
MAX_ENGINES_PER_REQUEST = 2
OPEN_REQUEST_POLL_S = 0.5
REFUSAL_REASONS = ("captcha", "too many requests", "access denied", "challenge", "rate_limited")
TIMEOUT_REASON = "timeout"
FAILURES_PER_REFUSAL = 3
UNREADABLE_STATE_ERRORS = frozenset(
    {sqlite3.SQLITE_ERROR, sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB}
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Allowance:
    requests: int
    period_s: float


@dataclass(frozen=True)
class Source:
    name: str
    group: SourceGroup
    pause_s: float
    max_jitter_s: float = 0
    allowance: Allowance | None = None
    provider: str | None = None


@dataclass(frozen=True)
class Reservation:
    id: str
    sources: tuple[str, ...]
    waited: bool = False


@dataclass
class _SourceState:
    name: str
    reservation_id: str | None = None
    reserved_until: float = 0
    last_asked_at: float = 0
    pause_ends_at: float = 0
    rest_ends_at: float = 0
    refusals: int = 0
    failures: int = 0
    period_started_at: float = 0
    period_requests: int = 0


OPEN_SOURCE_ALLOWANCES = {
    "mwmbl": Allowance(1000, 30 * DAY_S),
    "keenable": Allowance(1000, HOUR_S),
}
TOPIC_SOURCES = (
    Source("stackoverflow", "code", pause_s=6, allowance=Allowance(300, DAY_S)),
    Source("github", "code", pause_s=6),
    Source("mdn", "code", pause_s=6),
    Source("arxiv", "science", pause_s=3),
    Source("wikipedia", "science", pause_s=3),
)
BROWSER_SOURCE = Source("duckduckgo-browser", "backup", pause_s=30, provider="duckduckgo")

_CREATE_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS discovery_sources (
        name TEXT PRIMARY KEY,
        reservation_id TEXT,
        reserved_until REAL NOT NULL,
        last_asked_at REAL NOT NULL,
        pause_ends_at REAL NOT NULL,
        rest_ends_at REAL NOT NULL,
        refusals INTEGER NOT NULL,
        failures INTEGER NOT NULL,
        period_started_at REAL NOT NULL,
        period_requests INTEGER NOT NULL
    ) STRICT
"""
_COLUMNS = tuple(field.name for field in fields(_SourceState))
_READ_SQL = f"SELECT {', '.join(_COLUMNS)} FROM discovery_sources"
_SAVE_SQL = (
    f"INSERT OR REPLACE INTO discovery_sources ({', '.join(_COLUMNS)}) "
    f"VALUES ({', '.join(f':{column}' for column in _COLUMNS)})"
)

type _States = dict[str, _SourceState]


def configured_sources(
    open_sources: Iterable[str],
    engines: Iterable[str],
    engine_pause_s: float,
) -> tuple[Source, ...]:
    sources: dict[str, Source] = {}
    for source in (
        *(
            Source(name, "open", OPEN_SOURCE_PAUSE_S, allowance=OPEN_SOURCE_ALLOWANCES.get(name))
            for name in open_sources
        ),
        *(Source(name, "engine", engine_pause_s, ENGINE_MAX_JITTER_S) for name in engines),
        *TOPIC_SOURCES,
    ):
        sources.setdefault(source.name, source)
    return tuple(sources.values())


def _is_refusal(reason: str) -> bool:
    return any(marker in reason.casefold() for marker in REFUSAL_REASONS)


def _is_timeout(reason: str) -> bool:
    return TIMEOUT_REASON in reason.casefold()


def _is_unreadable(error: Exception) -> bool:
    code = getattr(error, "sqlite_errorcode", sqlite3.SQLITE_CORRUPT)
    return code & 0xFF in UNREADABLE_STATE_ERRORS


def _longest_engine_pause_s(sources: Sequence[Source]) -> float:
    return max(
        (source.pause_s + source.max_jitter_s for source in sources if source.group == "engine"),
        default=0,
    )


def provider_of(source: Source) -> str:
    return source.provider or source.name


class SourceSchedule:
    def __init__(
        self,
        path: str,
        sources: Sequence[Source],
        *,
        rest_s: Sequence[float],
        reservation_s: float,
        clock: Callable[[], float] = time.time,
        random: Callable[[], float] = random.random,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.sources = tuple(sources)
        self._path = Path(path)
        self._by_name = {source.name: source for source in self.sources}
        self._rest_s = tuple(rest_s)
        self._reservation_s = reservation_s
        self._clock = clock
        self._random = random
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last_states: _States = self._with_defaults({})
        self._is_in_memory = False
        self._initialized_file: tuple[int, int] | None = None

    async def reserve(self, names: Sequence[str], wait_s: float) -> Reservation | None:
        wanted = [self._by_name[name] for name in dict.fromkeys(names) if name in self._by_name]
        if not wanted:
            return None
        asked_at = self._clock()
        gives_up_at = asked_at + wait_s
        engine_awaited_until = min(gives_up_at, asked_at + _longest_engine_pause_s(wanted))
        waited = False
        while True:
            reservation, next_free_at = await self._reserve_or_give_back(
                wanted, engine_awaited_until
            )
            if reservation is not None:
                return replace(reservation, waited=waited) if waited else reservation
            if next_free_at > gives_up_at:
                return None
            waited = True
            await self._sleep(max(0.0, next_free_at - self._clock()))

    async def release(
        self,
        reservation: Reservation,
        failures: Sequence[DiscoveryEngineFailure] | None,
        *,
        sent: bool = True,
    ) -> None:
        await asyncio.shield(
            asyncio.to_thread(
                self._change,
                lambda states: self._end_requests(
                    states, reservation, failures, sent=sent
                ),
            )
        )

    async def resting(self) -> dict[str, float]:
        return await asyncio.to_thread(self._change, self._rest_ends)

    async def _reserve_or_give_back(
        self, wanted: Sequence[Source], engine_awaited_until: float
    ) -> tuple[Reservation | None, float]:
        attempt = asyncio.ensure_future(
            asyncio.to_thread(
                self._change,
                lambda states: self._reserve_free_sources(states, wanted, engine_awaited_until),
            )
        )
        try:
            return await asyncio.shield(attempt)
        except asyncio.CancelledError:
            await asyncio.shield(self._give_back(attempt))
            raise

    async def _give_back(
        self, attempt: Awaitable[tuple[Reservation | None, float]]
    ) -> None:
        reservation, _next_free_at = await attempt
        if reservation is not None:
            await self.release(reservation, None, sent=False)

    def _reserve_free_sources(
        self, states: _States, wanted: Sequence[Source], engine_awaited_until: float
    ) -> tuple[Reservation | None, float]:
        now = self._clock()
        free_at = {source.name: self._free_at(states, source, now) for source in wanted}
        chosen = self._choose(
            sorted(
                (source for source in wanted if free_at[source.name] <= now),
                key=lambda source: states[source.name].last_asked_at,
            )
        )
        if not chosen:
            return None, min(free_at.values())
        engine_free_at = min(
            (free_at[source.name] for source in wanted if source.group == "engine"),
            default=now,
        )
        if now < engine_free_at <= engine_awaited_until:
            return None, engine_free_at
        reservation = Reservation(uuid.uuid4().hex, tuple(source.name for source in chosen))
        for source in chosen:
            self._start_request(states[source.name], source, reservation.id, now)
        return reservation, now

    @staticmethod
    def _choose(free: Sequence[Source]) -> list[Source]:
        chosen: list[Source] = []
        for source in free:
            engines = sum(item.group == "engine" for item in chosen)
            if source.group == "engine" and engines == MAX_ENGINES_PER_REQUEST:
                continue
            if provider_of(source) not in map(provider_of, chosen):
                chosen.append(source)
        return chosen

    def _free_at(self, states: _States, source: Source, now: float) -> float:
        state = states[source.name]
        provider_is_free_at = max(
            now + OPEN_REQUEST_POLL_S
            if other.reservation_id is not None and other.reserved_until > now
            else other.pause_ends_at
            for other in (states[name] for name in self._sources_of_the_provider(source))
        )
        allowance = source.allowance
        allowance_is_back_at = (
            state.period_started_at + allowance.period_s
            if allowance is not None and state.period_requests >= allowance.requests
            else now
        )
        return max(provider_is_free_at, state.rest_ends_at, allowance_is_back_at)

    def _sources_of_the_provider(self, source: Source) -> list[str]:
        return [item.name for item in self.sources if provider_of(item) == provider_of(source)]

    def _start_request(
        self, state: _SourceState, source: Source, reservation_id: str, now: float
    ) -> None:
        state.reservation_id = reservation_id
        state.reserved_until = now + self._reservation_s
        state.pause_ends_at = state.reserved_until + self._pause_s(source)
        state.last_asked_at = now
        if source.allowance is None:
            return
        if now >= state.period_started_at + source.allowance.period_s:
            state.period_started_at = now
            state.period_requests = 0
        state.period_requests += 1

    def _pause_s(self, source: Source) -> float:
        return source.pause_s + source.max_jitter_s * self._random()

    def _end_requests(
        self,
        states: _States,
        reservation: Reservation,
        failures: Sequence[DiscoveryEngineFailure] | None,
        *,
        sent: bool = True,
    ) -> None:
        now = self._clock()
        for name in reservation.sources:
            state = states[name]
            if state.reservation_id != reservation.id:
                continue
            source = self._by_name[name]
            state.reservation_id = None
            state.pause_ends_at = now + self._pause_s(source)
            if (
                not sent
                and source.allowance is not None
                and now < state.period_started_at + source.allowance.period_s
            ):
                state.period_requests = max(0, state.period_requests - 1)
            if failures is not None:
                self._count_answer(
                    states,
                    source,
                    [failure.reason for failure in failures if failure.engine == name],
                    now,
                )

    def _count_answer(
        self, states: _States, source: Source, reasons: Sequence[str], now: float
    ) -> None:
        state = states[source.name]
        if not reasons:
            state.refusals = 0
            state.failures = 0
            return
        if any(map(_is_refusal, reasons)):
            for name in self._refused_with(source):
                self._start_rest(states[name], now)
            return
        if all(map(_is_timeout, reasons)):
            return
        state.failures += 1
        if state.failures >= FAILURES_PER_REFUSAL:
            self._start_rest(state, now)

    def _refused_with(self, source: Source) -> list[str]:
        return self._sources_of_the_provider(source) if source.group == "backup" else [source.name]

    def _start_rest(self, state: _SourceState, now: float) -> None:
        state.failures = 0
        state.refusals += 1
        state.rest_ends_at = now + self._rest_s[min(state.refusals, len(self._rest_s)) - 1]

    def _rest_ends(self, states: _States) -> dict[str, float]:
        now = self._clock()
        return {
            name: state.rest_ends_at for name, state in states.items() if state.rest_ends_at > now
        }

    def _with_defaults(self, stored: _States) -> _States:
        return {
            name: replace(stored[name]) if name in stored else _SourceState(name)
            for name in self._by_name
        }

    def _file_identity(self) -> tuple[int, int] | None:
        try:
            info = self._path.stat()
        except OSError:
            return None
        return (info.st_dev, info.st_ino)

    def _change[T](self, change: Callable[[_States], T]) -> T:
        with self._lock:
            if not self._is_in_memory:
                try:
                    return self._change_stored(change)
                except (OSError, sqlite3.Error) as error:
                    logger.warning(
                        "the discovery state cannot be written and is kept in memory: %s", error
                    )
                    self._initialized_file = None
                    self._is_in_memory = True
            return change(self._last_states)

    def _change_stored[T](self, change: Callable[[_States], T]) -> T:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            return self._transact(change)
        except (sqlite3.Error, UnicodeDecodeError) as error:
            if not _is_unreadable(error):
                raise
            logger.warning("the discovery state is unreadable and starts empty: %s", error)
        self._initialized_file = None
        self._path.unlink(missing_ok=True)
        return self._transact(change)

    def _transact[T](self, change: Callable[[_States], T]) -> T:
        before_identity = self._file_identity()
        needs_init = (
            self._initialized_file is None
            or before_identity is None
            or before_identity != self._initialized_file
        )
        try:
            with closing(sqlite3.connect(self._path, timeout=10)) as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                if needs_init:
                    connection.execute(_CREATE_TABLE_SQL)
                    [damage] = connection.execute("PRAGMA quick_check(1)").fetchone()
                    if damage != "ok":
                        raise sqlite3.DatabaseError(damage)
                stored = {
                    row[0]: _SourceState(*row) for row in connection.execute(_READ_SQL).fetchall()
                }
                states = self._with_defaults(stored)
                result = change(states)
                connection.executemany(
                    _SAVE_SQL,
                    [
                        asdict(state)
                        for name, state in states.items()
                        if state != stored.get(name, _SourceState(name))
                    ],
                )
        except Exception:
            self._initialized_file = None
            raise
        if needs_init:
            self._initialized_file = self._file_identity()
        self._last_states = states
        return result
