from datetime import UTC, datetime

from orchestrator.politeness import HostPoliteness, parse_retry_after


def test_retry_after_accepts_delta_seconds_and_http_date_with_bounds():
    now = datetime(2026, 8, 7, 10, 0, tzinfo=UTC)

    assert parse_retry_after("12", now=now, max_delay_s=60) == 12
    assert parse_retry_after("120", now=now, max_delay_s=60) == 60
    assert (
        parse_retry_after(
            "Fri, 07 Aug 2026 10:00:30 GMT",
            now=now,
            max_delay_s=60,
        )
        == 30
    )
    assert parse_retry_after("invalid", now=now, max_delay_s=60) is None
    assert parse_retry_after("\u00b2", now=now, max_delay_s=60) is None


def test_host_politeness_applies_delay_jitter_and_adaptive_cooldown():
    clock = [0.0]
    sleeps = []

    async def sleep(delay):
        sleeps.append(delay)
        clock[0] += delay

    policy = HostPoliteness(
        default_delay_s=1.0,
        max_jitter_s=0.2,
        max_cooldown_s=60,
        clock=lambda: clock[0],
        sleep=sleep,
    )

    async def exercise():
        await policy.wait("example.com", robots_delay_s=2.0)
        policy.record("example.com", status_code=429, retry_after_s=10)
        await policy.wait("example.com", robots_delay_s=2.0)
        policy.record("example.com", status_code=403, retry_after_s=None)
        await policy.wait("example.com", robots_delay_s=2.0)
        policy.record("example.com", status_code=200, retry_after_s=None)

    import anyio

    anyio.run(exercise)

    assert sleeps[0] >= 10
    assert sleeps[1] >= 2
    assert policy.cooldown_failures("example.com") == 0


def test_host_politeness_does_not_shorten_cooldown_added_during_wait():
    clock = [0.0]
    sleeps = []
    policy = None

    async def sleep(delay):
        sleeps.append(delay)
        if len(sleeps) == 1:
            policy.record("example.com", status_code=429, retry_after_s=10)
        clock[0] += delay

    policy = HostPoliteness(
        default_delay_s=2,
        max_jitter_s=0,
        max_cooldown_s=60,
        clock=lambda: clock[0],
        sleep=sleep,
    )

    async def exercise():
        await policy.wait("example.com", robots_delay_s=None)
        await policy.wait("example.com", robots_delay_s=None)

    import anyio

    anyio.run(exercise)

    assert sum(sleeps) >= 10
    assert len(sleeps) == 2


def test_host_politeness_evicts_idle_host_state():
    clock = [0.0]
    policy = HostPoliteness(
        default_delay_s=1,
        max_jitter_s=0,
        max_cooldown_s=60,
        clock=lambda: clock[0],
        sleep=lambda _delay: None,
    )

    async def exercise():
        await policy.wait("first.example", robots_delay_s=None)
        policy.record("first.example", status_code=200, retry_after_s=None)
        clock[0] = 2
        await policy.wait("second.example", robots_delay_s=None)

    import anyio

    anyio.run(exercise)

    assert "first.example" not in policy._locks
    assert "first.example" not in policy._next_allowed


def test_politeness_wait_holds_no_crawl4ai_global_slot_and_honors_429_cooldown():
    import asyncio

    from orchestrator.outcome_codes import FetchOutcomeCode
    from orchestrator.tests.crawl4ai_stub import StubbedCrawl4ai, page_answer, stubbed_extractor
    from orchestrator.tests.virtual_time import run_in_virtual_time
    from orchestrator.types import FetchIdentity, FetchOptions

    first = "https://example.com/1"
    second = "https://example.com/2"
    other = "https://other.example/page"
    crawl4ai = StubbedCrawl4ai(
        {
            first: page_answer(first, "", html="", status=429, success=False),
            second: page_answer(second, "ok"),
            other: page_answer(other, "other"),
        },
        seconds={first: 1.0, second: 0.5, other: 0.5},
    )
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=1,
        per_host_concurrency=1,
        timeout_s=25,
    )
    politeness = HostPoliteness(
        default_delay_s=0.5,
        max_jitter_s=0.0,
        max_cooldown_s=60,
    )

    async def fetch_site_url(url: str):
        await politeness.wait("example.com", robots_delay_s=10.0)
        [outcome] = await extractor.fetch(
            [url],
            frozenset({"markdown"}),
            False,
            FetchOptions(identity=FetchIdentity.SITE_CRAWLER),
        )
        politeness.record("example.com", status_code=outcome.status_code, retry_after_s=None)
        return outcome

    async def exercise():
        first_outcome = await fetch_site_url(first)
        second_task = asyncio.create_task(fetch_site_url(second))
        await asyncio.sleep(1.0)
        [other_outcome] = await extractor.fetch(
            [other],
            frozenset({"markdown"}),
            False,
            FetchOptions(identity=FetchIdentity.REQUESTED_PAGE),
        )
        second_outcome = await second_task
        return first_outcome, other_outcome, second_outcome

    outcomes, _elapsed = run_in_virtual_time(exercise)

    assert [outcome.code for outcome in outcomes] == [
        FetchOutcomeCode.RATE_LIMITED,
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CONTENT,
    ]
    assert crawl4ai.sent_at[other] < crawl4ai.sent_at[second]
    assert crawl4ai.sent_at[second] >= 10.0


def test_concurrent_same_host_waiters_respect_403_cooldown_added_before_dispatch():
    import asyncio

    from orchestrator.tests.virtual_time import run_in_virtual_time

    politeness = HostPoliteness(
        default_delay_s=1.0,
        max_jitter_s=0.0,
        max_cooldown_s=60,
    )
    dispatched = []

    async def worker(name: str, *, record_403: bool = False):
        await politeness.wait("example.com", robots_delay_s=None)
        dispatched.append((name, asyncio.get_running_loop().time()))
        if record_403:
            await asyncio.sleep(0.2)
            politeness.record("example.com", status_code=403, retry_after_s=5)

    async def exercise():
        await asyncio.gather(
            worker("first", record_403=True),
            worker("second"),
            worker("third"),
        )

    run_in_virtual_time(exercise)

    by_name = dict(dispatched)
    assert by_name["first"] == 0.0
    assert by_name["second"] >= 5.2
    assert by_name["third"] >= by_name["second"] + 1.0
