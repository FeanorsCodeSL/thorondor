import argparse
import asyncio
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import IntEnum

import httpx

from .clients.searxng_client import DiscoveryUnavailable, SearxngDiscovery
from .discovery_stage import (
    FEWEST_JUDGED_RESULTS,
    FEWEST_MATCHING_RESULTS,
    GENERAL_GROUPS,
    NO_SOURCE,
    ask_sources,
    count_matching_results,
    source_names,
)
from .interfaces import DiscoverySchedule, SearchDiscovery
from .models import SearchResponse
from .pipeline_seams import build_source_schedule
from .settings import Settings, load_settings

QUESTION = "Playwright vs Selenium flaky tests"
SERVICE_URL = "http://127.0.0.1:8080"
SERVICE_ANSWER_MARGIN_S = 10
FEWEST_SOURCES = 2
SEARXNG_GROUPS = (*GENERAL_GROUPS, "code", "science")
MAX_WORD_CHARS = 64


class CheckResult(IntEnum):
    PASSED = 0
    FAILED = 3
    UNDECIDED = 4


@dataclass(frozen=True)
class _CandidateDeps:
    discovery: SearchDiscovery
    source_schedule: DiscoverySchedule


@dataclass(frozen=True)
class _SourceVerdict:
    source: str
    result: str
    reason: str | None = None
    results: int = 0
    matching: int = 0

    @property
    def was_asked(self) -> bool:
        return self.result != "not_asked"

    @property
    def has_passed(self) -> bool:
        return self.result == "passed"


def _report(step: str, **values: object) -> None:
    print(step, *(f"{name}={value}" for name, value in values.items() if value is not None))


def _word(text: str) -> str:
    word = re.sub(r"[^\w.-]+", "_", text.replace(QUESTION, ""), flags=re.ASCII)
    return word[:MAX_WORD_CHARS] or "unknown"


def _failed(source: str, reason: str) -> _SourceVerdict:
    return _SourceVerdict(source, "failed", _word(reason))


async def _check_source(deps: _CandidateDeps, source: str, ends_at: float) -> _SourceVerdict:
    answer = await ask_sources(deps, QUESTION, [source], None, ends_at)
    if answer.failure_reason == NO_SOURCE:
        return _SourceVerdict(source, "not_asked", "busy")
    if answer.outcome is None:
        return _failed(source, answer.failure_reason)
    if answer.outcome.unresponsive_engines:
        return _failed(source, answer.outcome.unresponsive_engines[0].reason)
    results = len(answer.outcome.results)
    matching = count_matching_results(QUESTION, answer.outcome.results)
    passes = results >= FEWEST_JUDGED_RESULTS and matching >= FEWEST_MATCHING_RESULTS
    return _SourceVerdict(
        source, "passed" if passes else "failed", results=results, matching=matching
    )


async def _check_sources(
    deps: _CandidateDeps, sources: Sequence[str], time_s: float
) -> list[_SourceVerdict]:
    try:
        listed = await deps.discovery.known_sources(sources)
    except DiscoveryUnavailable as error:
        return [_failed(source, error.reason) for source in sources]
    ends_at = asyncio.get_running_loop().time() + time_s
    return [
        *(_failed(source, "not_listed") for source in sources if source not in listed),
        *await asyncio.gather(*(_check_source(deps, source, ends_at) for source in listed)),
    ]


async def check_candidate(
    discovery: SearchDiscovery, schedule: DiscoverySchedule, time_s: float
) -> CheckResult:
    configured = source_names(schedule, *GENERAL_GROUPS)
    resting = await schedule.resting()
    verdicts = [
        _SourceVerdict(source, "not_asked", "resting") for source in configured if source in resting
    ]
    sources = [source for source in configured if source not in resting]
    if len(sources) >= FEWEST_SOURCES:
        verdicts += await _check_sources(_CandidateDeps(discovery, schedule), sources, time_s)
    asked = sum(verdict.was_asked for verdict in verdicts)
    passed = sum(verdict.has_passed for verdict in verdicts)
    if asked < FEWEST_SOURCES:
        result, name = CheckResult.UNDECIDED, "undecided"
    elif passed >= FEWEST_SOURCES and 2 * passed >= asked:
        result, name = CheckResult.PASSED, "accepted"
    else:
        result, name = CheckResult.FAILED, "refused"
    for verdict in verdicts:
        _report(
            "source_check",
            source=_word(verdict.source),
            result=verdict.result,
            reason=verdict.reason,
            results=verdict.results,
            matching=verdict.matching,
        )
    _report("candidate_check", result=name, passed=passed, asked=asked)
    return result


async def check_service(client: httpx.AsyncClient, sources: Iterable[str]) -> CheckResult:
    names = set(sources)
    try:
        response = await client.post(f"{SERVICE_URL}/v1/search", json={"query": QUESTION})
        if response.status_code != httpx.codes.OK:
            _report("service_check", result="failed", reason=f"http_{response.status_code}")
            return CheckResult.FAILED
        answer = SearchResponse.model_validate(response.json())
    except (httpx.HTTPError, ValueError) as error:
        _report("service_check", result="failed", reason=type(error).__name__)
        return CheckResult.FAILED
    searxng_results = sum(
        item.contribution_count
        for item in answer.stats.engine_contributions
        if item.engine in names
    )
    passes = bool(answer.passages) and searxng_results > 0
    _report(
        "service_check",
        result="passed" if passes else "failed",
        passages=len(answer.passages),
        searxng_results=searxng_results,
    )
    return CheckResult.PASSED if passes else CheckResult.FAILED


async def _check_searxng_at(url: str, settings: Settings) -> CheckResult:
    async with httpx.AsyncClient(timeout=settings.discovery_timeout_s) as client:
        return await check_candidate(
            SearxngDiscovery(
                url,
                client=client,
                api_key=settings.searxng_api_key,
                config_cache_ttl_s=settings.searxng_config_cache_ttl_s,
            ),
            build_source_schedule(settings),
            settings.discovery_timeout_s,
        )


async def _check_running_service(settings: Settings) -> CheckResult:
    longest_answer_s = settings.admission_wait_s + settings.search_route_deadline_s
    async with httpx.AsyncClient(timeout=longest_answer_s + SERVICE_ANSWER_MARGIN_S) as client:
        return await check_service(
            client, source_names(build_source_schedule(settings), *SEARXNG_GROUPS)
        )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m orchestrator.discovery_check",
        description="Ask a SearXNG, or the running service, one fixed question.",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--searxng-url", help="the address of the SearXNG to check")
    target.add_argument("--service", action="store_true", help="check the running service")
    options = parser.parse_args(arguments)
    settings = load_settings()
    return asyncio.run(
        _check_running_service(settings)
        if options.service
        else _check_searxng_at(options.searxng_url, settings)
    )


if __name__ == "__main__":
    raise SystemExit(main())
