import asyncio
import logging
import re
import time
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from inspect import isawaitable
from typing import Protocol
from urllib.parse import unquote

from .clients.searxng_client import DiscoveryUnavailable
from .interfaces import DiscoveryBackup, DiscoverySchedule, SearchDiscovery
from .merge import merge_dedup
from .models import (
    EngineContribution,
    RestingEngine,
    SearchRequest,
    SearchStats,
    SubqueryDiagnostic,
    UnresponsiveEngine,
)
from .normalize import normalize_url, truncate_utf8
from .observability import query_hash
from .resource_policy import ResourcePolicy
from .selection import OperatorDomainLists, domain_lists, within_domain_lists
from .source_schedule import Reservation, SourceGroup, provider_of
from .types import DiscoveryEngineFailure, DiscoveryOutcome, DiscoveryResult

ENOUGH_URLS = 5
BACKUP_TIME_S = 10
LARGEST_BACKUP_SHARE = 1 / 3
SHORTEST_STEP_S = 1
COMPARED_RESULTS = 10
FEWEST_JUDGED_RESULTS = 5
FEWEST_MATCHING_RESULTS = 2
OFF_TOPIC = "off_topic"
TIMEOUT = "timeout"
NO_SOURCE = "search_provider_unavailable"
UNAVAILABLE = "unavailable"
REPORTED_FAILURES = frozenset(
    {TIMEOUT, "transport_error", "upstream_status_error", "malformed_response"}
)
GENERAL_GROUPS: tuple[SourceGroup, ...] = ("open", "engine")
WORD = re.compile(r"[^\W\d_]{4,}")

logger = logging.getLogger(__name__)


class SourceDeps(Protocol):
    @property
    def discovery(self) -> SearchDiscovery: ...

    @property
    def source_schedule(self) -> DiscoverySchedule: ...


class DiscoveryDeps(SourceDeps, OperatorDomainLists, Protocol):
    @property
    def resource_policy(self) -> ResourcePolicy: ...

    @property
    def url_safety(
        self,
    ) -> Callable[[list[DiscoveryResult]], list[DiscoveryResult] | Awaitable[list[DiscoveryResult]]]: ...


class SearchDependencyUnavailable(Exception):
    def __init__(self, dependency: str, reason: str) -> None:
        super().__init__(reason)
        self.dependency = dependency
        self.reason = reason


@dataclass(frozen=True)
class SourceAnswer:
    query: str
    sources: tuple[str, ...]
    outcome: DiscoveryOutcome | None
    failure_reason: str | None
    elapsed_ms: int

    @property
    def is_outage(self) -> bool:
        return self.failure_reason not in (None, NO_SOURCE)


def source_names(schedule: DiscoverySchedule, *groups: str) -> list[str]:
    return [source.name for source in schedule.sources if source.group in groups]


def _sources_that_share_the_provider(schedule: DiscoverySchedule, name: str) -> set[str]:
    providers = {provider_of(source) for source in schedule.sources if source.name == name}
    return {source.name for source in schedule.sources if provider_of(source) in providers}


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _remaining_s(ends_at: float) -> float:
    return ends_at - asyncio.get_running_loop().time()


async def _reserve_listed_sources(
    deps: SourceDeps,
    names: Sequence[str],
    freshness: str | None,
    ends_at: float,
) -> Reservation | None:
    while True:
        async with asyncio.timeout_at(ends_at):
            known = await deps.discovery.known_sources(names, freshness)
        reservation = await deps.source_schedule.reserve(known, _remaining_s(ends_at))
        if reservation is None:
            return None
        if not reservation.waited and not getattr(
            deps.discovery, "config_cache_is_expired", lambda: False
        )():
            return reservation
        listed: tuple[str, ...] = ()
        try:
            async with asyncio.timeout_at(ends_at):
                listed = tuple(
                    await deps.discovery.known_sources(
                        reservation.sources,
                        freshness,
                        refresh=reservation.waited,
                    )
                )
        finally:
            gone = tuple(name for name in reservation.sources if name not in listed)
            if gone:
                await deps.source_schedule.release(
                    Reservation(reservation.id, gone),
                    None,
                    sent=False,
                )
        if listed:
            return Reservation(reservation.id, listed, waited=reservation.waited)


async def _send(
    schedule: DiscoverySchedule,
    reservation: Reservation,
    query: str,
    ends_at: float,
    search: Callable[[], Awaitable[DiscoveryOutcome]],
) -> DiscoveryOutcome:
    started_at = time.time()
    started = time.perf_counter()
    failures = None
    try:
        async with asyncio.timeout_at(ends_at):
            outcome = await search()
        failures = outcome.unresponsive_engines
        return outcome
    finally:
        logger.info(
            "discovery_request",
            extra={
                "event": "discovery_request",
                "sources": list(reservation.sources),
                "started_at": round(started_at, 3),
                "query_hash": query_hash(query),
                "elapsed_ms": _elapsed_ms(started),
            },
        )
        await schedule.release(reservation, failures)


async def _answer(
    schedule: DiscoverySchedule,
    query: str,
    ends_at: float,
    reserve: Callable[[], Awaitable[Reservation | None]],
    search: Callable[[Sequence[str]], Awaitable[DiscoveryOutcome]],
) -> SourceAnswer:
    started = time.perf_counter()
    sources: tuple[str, ...] = ()
    outcome = None
    failure_reason = None
    try:
        reservation = await reserve()
        if reservation is None:
            failure_reason = NO_SOURCE
        else:
            sources = reservation.sources
            outcome = await _send(schedule, reservation, query, ends_at, lambda: search(sources))
    except TimeoutError:
        failure_reason = TIMEOUT
    except DiscoveryUnavailable as exc:
        failure_reason = exc.reason if exc.reason in REPORTED_FAILURES else UNAVAILABLE
    return SourceAnswer(query, sources, outcome, failure_reason, _elapsed_ms(started))


async def ask_sources(
    deps: SourceDeps,
    query: str,
    names: Sequence[str],
    freshness: str | None,
    ends_at: float,
) -> SourceAnswer:
    return await _answer(
        deps.source_schedule,
        query,
        ends_at,
        lambda: _reserve_listed_sources(deps, names, freshness, ends_at),
        lambda sources: deps.discovery.search(query, sources, freshness),
    )


async def _ask_backup(
    schedule: DiscoverySchedule,
    backup: DiscoveryBackup,
    query: str,
    freshness: str | None,
    ends_at: float,
) -> SourceAnswer:
    async def search(_sources: Sequence[str]) -> DiscoveryOutcome:
        try:
            return await backup.search(query, freshness)
        except (TimeoutError, DiscoveryUnavailable):
            raise
        except Exception as exc:
            raise DiscoveryUnavailable(UNAVAILABLE) from exc

    return await _answer(
        schedule,
        query,
        ends_at,
        lambda: schedule.reserve([backup.source], _remaining_s(ends_at)),
        search,
    )


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _long_words(query: str) -> list[str]:
    return [word for word in WORD.findall(_plain(query)) if word.islower()]


def count_matching_results(query: str, results: Sequence[DiscoveryResult]) -> int:
    words = _long_words(query)
    texts = (
        _plain(f"{result.title} {result.snippet} {unquote(result.url)}")
        for result in results[:COMPARED_RESULTS]
    )
    return sum(any(word in text for word in words) for text in texts)


def _contributors(result: DiscoveryResult) -> set[str]:
    return {item.engine for item in result.contributions} or {result.engine}


def _results_of(source: str, results: Sequence[DiscoveryResult]) -> list[DiscoveryResult]:
    def position(result: DiscoveryResult) -> float:
        positions = [
            item.position
            for item in result.contributions
            if item.engine == source and item.position is not None
        ]
        return min(positions, default=float("inf"))

    return sorted((item for item in results if source in _contributors(item)), key=position)


def _is_off_topic(query: str, results: Sequence[DiscoveryResult]) -> bool:
    return (
        len(results) >= FEWEST_JUDGED_RESULTS
        and count_matching_results(query, results) < FEWEST_MATCHING_RESULTS
    )


def _off_topic_sources(answer: SourceAnswer) -> set[str]:
    outcome = answer.outcome
    if outcome is None or not _long_words(answer.query):
        return set()
    return {
        source
        for source in answer.sources
        if _is_off_topic(answer.query, _results_of(source, outcome.results))
    }


def _without_results_of(answer: SourceAnswer, off_topic: set[str]) -> SourceAnswer:
    outcome = answer.outcome
    if outcome is None or not off_topic:
        return answer
    return SourceAnswer(
        query=answer.query,
        sources=answer.sources,
        outcome=DiscoveryOutcome(
            [result for result in outcome.results if not _contributors(result) <= off_topic],
            [
                *outcome.unresponsive_engines,
                *(DiscoveryEngineFailure(source, OFF_TOPIC) for source in off_topic),
            ],
        ),
        failure_reason=answer.failure_reason,
        elapsed_ms=answer.elapsed_ms,
    )


def _without_off_topic_results(answers: Sequence[SourceAnswer]) -> list[SourceAnswer]:
    asked: defaultdict[str, set[str]] = defaultdict(set)
    off_topic: defaultdict[str, set[str]] = defaultdict(set)
    for answer in answers:
        asked[answer.query].update(answer.sources)
        off_topic[answer.query].update(_off_topic_sources(answer))
    return [
        answer
        if off_topic[answer.query] == asked[answer.query]
        else _without_results_of(answer, off_topic[answer.query].intersection(answer.sources))
        for answer in answers
    ]


async def _safe_candidates(
    deps: DiscoveryDeps,
    candidates: list[DiscoveryResult],
) -> list[DiscoveryResult]:
    try:
        filtered = deps.url_safety(candidates)
        if isawaitable(filtered):
            filtered = await filtered
    except Exception:
        return []
    return filtered if isinstance(filtered, list) else []


class _Findings:
    def __init__(self, req: SearchRequest, deps: DiscoveryDeps, max_urls: int) -> None:
        self._deps = deps
        self._domain_lists = domain_lists(req, deps)
        self._enough_urls = min(ENOUGH_URLS, max_urls)
        self._checked: set[str] = set()
        self._safe: set[str] = set()
        self._received: list[SourceAnswer] = []
        self.answers: list[SourceAnswer] = []
        self.merged: list[DiscoveryResult] = []

    @property
    def outcomes(self) -> list[DiscoveryOutcome]:
        return [answer.outcome for answer in self.answers if answer.outcome is not None]

    @property
    def safe(self) -> list[DiscoveryResult]:
        return [result for result in self.merged if normalize_url(result.url) in self._safe]

    @property
    def are_too_few(self) -> bool:
        return len(within_domain_lists(self.safe, *self._domain_lists)) < self._enough_urls

    async def add(self, answers: Sequence[SourceAnswer]) -> None:
        self._received.extend(answers)
        self.answers = _without_off_topic_results(self._received)
        self.merged = merge_dedup(
            [outcome.results for outcome in self.outcomes],
            [answer.query for answer in self.answers if answer.outcome is not None],
        )
        unchecked = [
            result for result in self.merged if normalize_url(result.url) not in self._checked
        ]
        if not unchecked:
            return
        self._checked.update(normalize_url(result.url) for result in unchecked)
        safe = await _safe_candidates(self._deps, unchecked)
        self._safe.update(normalize_url(result.url) for result in safe)


def _engine_contributions(outcomes: Sequence[DiscoveryOutcome]) -> list[EngineContribution]:
    counts = Counter(
        engine
        for outcome in outcomes
        for result in outcome.results
        for engine in _contributors(result)
        if engine
    )
    return [
        EngineContribution(engine=truncate_utf8(engine, 128), contribution_count=count)
        for engine, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:32]
    ]


def _report(stats: SearchStats, findings: _Findings, resting: dict[str, float]) -> None:
    stats.subquery_diagnostics = [
        SubqueryDiagnostic(
            query=answer.query,
            status="ok" if answer.outcome is not None else "failed",
            elapsed_ms=answer.elapsed_ms,
            result_count=len(answer.outcome.results) if answer.outcome is not None else 0,
            failure_reason=answer.failure_reason,
        )
        for answer in findings.answers
    ]
    failures = sorted(
        {
            (failure.engine, failure.reason)
            for outcome in findings.outcomes
            for failure in outcome.unresponsive_engines
        }
    )
    stats.unresponsive_engines = [
        UnresponsiveEngine(engine=truncate_utf8(engine, 128), reason=truncate_utf8(reason, 256))
        for engine, reason in failures[:32]
    ]
    stats.resting_engines = [
        RestingEngine(engine=name, rest_ends_at=datetime.fromtimestamp(ends_at, UTC))
        for name, ends_at in sorted(resting.items())
    ]
    stats.engine_contributions = _engine_contributions(findings.outcomes)
    stats.urls_discovered = len(findings.merged)
    if failures or len(findings.outcomes) < len(findings.answers):
        stats.discovery_status = "degraded" if findings.merged else "unavailable"


async def discover(
    req: SearchRequest,
    deps: DiscoveryDeps,
    stats: SearchStats,
    subqueries: Sequence[str],
    max_urls: int,
    *,
    topic: str = "general",
    backup: DiscoveryBackup | None = None,
) -> list[DiscoveryResult]:
    schedule = deps.source_schedule
    deadline_s = deps.resource_policy.discovery_stage_deadline_s
    ends_at = asyncio.get_running_loop().time() + deadline_s
    backup_is_available = backup is not None and backup.source not in await schedule.resting()
    backup_time_s = (
        min(BACKUP_TIME_S, deadline_s * LARGEST_BACKUP_SHARE) if backup_is_available else 0
    )
    steps_end_at = ends_at - backup_time_s
    findings = _Findings(req, deps, max_urls)

    names = source_names(schedule, *GENERAL_GROUPS, topic)
    await findings.add(
        await asyncio.gather(
            *(ask_sources(deps, query, names, req.freshness, steps_end_at) for query in subqueries)
        )
    )

    if findings.are_too_few and _remaining_s(steps_end_at) > SHORTEST_STEP_S:
        left_out = {
            source
            for answer in findings.answers
            if answer.query == req.query
            for source in answer.sources
        }
        if backup_is_available:
            left_out |= _sources_that_share_the_provider(schedule, backup.source)
        engines = [name for name in source_names(schedule, "engine") if name not in left_out]
        answer = await ask_sources(deps, req.query, engines, req.freshness, steps_end_at)
        if answer.failure_reason != NO_SOURCE:
            await findings.add([answer])

    searxng_failed = not findings.outcomes and any(
        answer.is_outage for answer in findings.answers
    )

    if backup_is_available and findings.are_too_few:
        answer = await _ask_backup(schedule, backup, req.query, req.freshness, ends_at)
        if answer.failure_reason != NO_SOURCE:
            await findings.add([answer])

    _report(stats, findings, await schedule.resting())
    if searxng_failed and not findings.merged:
        raise SearchDependencyUnavailable("searxng", "searxng_unavailable")
    return findings.safe
