import asyncio
import time
from collections.abc import Iterable, Sequence
from pathlib import Path

from orchestrator import fakes
from orchestrator.pipeline import PipelineDeps
from orchestrator.resource_policy import ResourcePolicy
from orchestrator.source_schedule import Source, SourceSchedule, configured_sources
from orchestrator.tests.searxng_stub import (
    CLOCK_TOLERANCE_S,
    StubbedSearxng,
    searxng_discovery,
)
from orchestrator.types import DiscoveryEngineFailure

EPOCH = 1_800_000_000.0
WAKE_UP_TOLERANCE_S = 1.0

STAGE_DEADLINE_S = 30.0
RESERVATION_S = 30.0
REST_S = (3600.0, 21600.0, 86400.0)
ENGINES = ("duckduckgo", "yahoo", "seznam", "bing")
ENGINE_PAUSE_S = 10.0
HALF_OF_THE_RANDOM_PART_S = 2.0
PAUSE_AFTER_AN_ENGINE_S = ENGINE_PAUSE_S + HALF_OF_THE_RANDOM_PART_S

BACKUP_SOURCE = Source("spare-browser", "backup", pause_s=30)
BROWSER = Source("duckduckgo-browser", "backup", pause_s=30, provider="duckduckgo")
REFUSAL = "CAPTCHA"


def virtual_now() -> float:
    return EPOCH + time.monotonic()


def make_sources(
    engines: Sequence[str] = ENGINES,
    open_sources: Sequence[str] = ("mwmbl",),
    extra: Iterable[Source] = (),
    engine_pause_s: float = ENGINE_PAUSE_S,
) -> tuple[Source, ...]:
    return (*configured_sources(open_sources, engines, engine_pause_s), *extra)


def make_schedule(
    path: Path,
    sources: Sequence[Source] | None = None,
    *,
    random: float = 0.5,
) -> SourceSchedule:
    return SourceSchedule(
        str(path),
        make_sources() if sources is None else sources,
        rest_s=REST_S,
        reservation_s=RESERVATION_S,
        clock=virtual_now,
        random=lambda: random,
        sleep=asyncio.sleep,
    )


def assert_waited(waited_s: float, expected_s: float) -> None:
    assert expected_s - CLOCK_TOLERANCE_S <= waited_s <= expected_s + WAKE_UP_TOLERANCE_S


async def refuse(schedule: SourceSchedule, *names: str) -> None:
    for name in names:
        reservation = await schedule.reserve([name], 0)
        assert reservation is not None, f"{name} is not free"
        await schedule.release(reservation, [DiscoveryEngineFailure(name, REFUSAL)])


class FixedPlanner:
    def __init__(self, *subqueries: str) -> None:
        self._subqueries = list(subqueries)

    async def plan(self, _query: str) -> list[str]:
        return self._subqueries


def discovery_deps(
    searxng: StubbedSearxng,
    schedule: SourceSchedule,
    **overrides: object,
) -> PipelineDeps:
    values = {
        "discovery": searxng_discovery(searxng),
        "source_schedule": schedule,
        "resource_policy": ResourcePolicy(discovery_stage_deadline_s=STAGE_DEADLINE_S),
        **overrides,
    }
    return fakes.deps(**values)
