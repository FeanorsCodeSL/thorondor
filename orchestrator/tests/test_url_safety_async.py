import asyncio
import ipaddress
import threading

import anyio

import pytest

from orchestrator.types import DiscoveryResult
import orchestrator.url_safety as url_safety


def _policy(*, dns_lookup_timeout_s: float = 5.0) -> url_safety.UrlSafetyPolicy:
    return url_safety.UrlSafetyPolicy(
        blocked_ip_categories={
            "loopback",
            "link_local",
            "private",
            "reserved",
            "multicast",
            "unspecified",
        },
        blocked_special_ips={
            ipaddress.ip_address("169.254.169.254"),
            ipaddress.ip_address("fd00:ec2::254"),
        },
        nat64_networks=[ipaddress.ip_network("64:ff9b::/96")],
        six_to_four_networks=[ipaddress.ip_network("2002::/16")],
        ipv4_compat_networks=[ipaddress.ip_network("::/96")],
        dns_lookup_timeout_s=dns_lookup_timeout_s,
    )


def test_async_dns_safety_does_not_block_the_event_loop(monkeypatch):
    resolver_started = threading.Event()
    resolver_release = threading.Event()
    released_by_event_loop = []

    def slow_resolver(_host):
        resolver_started.set()
        released_by_event_loop.append(resolver_release.wait(timeout=1))
        return [ipaddress.ip_address("93.184.216.34")]

    monkeypatch.setattr(url_safety, "resolve_host_ips", slow_resolver)

    async def exercise():
        task = asyncio.create_task(url_safety.is_safe_crawl_url_async("https://slow.example", _policy()))
        assert await asyncio.wait_for(asyncio.to_thread(resolver_started.wait), timeout=1)
        resolver_release.set()
        return await task

    is_safe = anyio.run(exercise)

    assert is_safe is True
    assert released_by_event_loop == [True]


def test_async_discovery_filter_bounds_dns_workers(monkeypatch):
    active = 0
    peak = 0
    lock = threading.Lock()
    two_workers_started = threading.Event()

    def slow_resolver(_host):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            if active == 2:
                two_workers_started.set()
        try:
            two_workers_started.wait(timeout=1)
            return [ipaddress.ip_address("93.184.216.34")]
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(url_safety, "resolve_host_ips", slow_resolver)
    results = [
        DiscoveryResult(f"Title {index}", f"https://{index}.example", "snippet", "test", 1.0)
        for index in range(8)
    ]

    filtered = anyio.run(
        url_safety.filter_safe_discovery_results_async,
        results,
        _policy(),
        2,
    )

    assert filtered == results
    assert peak == 2


def test_async_url_safety_exceptions_fail_closed(monkeypatch):
    def failing_resolver(_host):
        raise RuntimeError("resolver failure")

    monkeypatch.setattr(url_safety, "resolve_host_ips", failing_resolver)
    result = DiscoveryResult("Title", "https://failure.example", "snippet", "test", 1.0)

    assert url_safety.is_safe_crawl_url(result.url, _policy()) is False
    assert anyio.run(url_safety.is_safe_crawl_url_async, result.url, _policy()) is False
    assert anyio.run(url_safety.filter_safe_discovery_results_async, [result], _policy(), 1) == []


@pytest.mark.parametrize("bad_timeout", [0, -1, float("nan"), float("inf"), float("-inf"), True])
def test_url_safety_policy_rejects_invalid_dns_lookup_timeout(bad_timeout):
    with pytest.raises(RuntimeError, match="DNS_LOOKUP_TIMEOUT_S"):
        _policy(dns_lookup_timeout_s=bad_timeout)


def test_async_dns_timeout_fails_closed_without_blocking_event_loop(monkeypatch):
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def stalled_resolver(_host):
        started.set()
        try:
            release.wait(timeout=5)
            return [ipaddress.ip_address("93.184.216.34")]
        finally:
            finished.set()

    monkeypatch.setattr(url_safety, "resolve_host_ips", stalled_resolver)
    policy = _policy(dns_lookup_timeout_s=0.05)

    try:
        is_safe = anyio.run(
            url_safety.is_safe_crawl_url_async,
            "https://stalled.example",
            policy,
        )
        assert is_safe is False
        assert started.is_set()
    finally:
        release.set()
        assert finished.wait(timeout=5)


def test_saturated_dns_pool_fails_closed_and_keeps_default_executor_responsive(monkeypatch):
    limit = url_safety.MAX_URL_SAFETY_CONCURRENCY
    all_started = threading.Event()
    release = threading.Event()
    all_finished = threading.Event()
    lock = threading.Lock()
    active_calls = 0
    completed_calls = 0
    extra_called = False

    def stalled_resolver(host):
        nonlocal active_calls, completed_calls, extra_called
        if host == "extra.example":
            extra_called = True
            return [ipaddress.ip_address("93.184.216.34")]
        if host == "recovered.example":
            return [ipaddress.ip_address("93.184.216.34")]
        with lock:
            active_calls += 1
            if active_calls == limit:
                all_started.set()
        try:
            release.wait(timeout=5)
            return [ipaddress.ip_address("93.184.216.34")]
        finally:
            with lock:
                completed_calls += 1
                if completed_calls == limit:
                    all_finished.set()

    monkeypatch.setattr(url_safety, "resolve_host_ips", stalled_resolver)
    policy = _policy(dns_lookup_timeout_s=0.05)

    async def exercise():
        initial = await asyncio.gather(
            *(
                url_safety.is_safe_crawl_url_async(f"https://stuck-{index}.example", policy)
                for index in range(limit)
            )
        )
        assert all_started.wait(timeout=2)
        default_executor_result = await asyncio.wait_for(
            asyncio.to_thread(lambda: "responsive"),
            timeout=1.0,
        )
        ip_literal_safe = await url_safety.is_safe_crawl_url_async(
            "https://93.184.216.34/page",
            policy,
        )
        overflow_safe = await url_safety.is_safe_crawl_url_async(
            "https://extra.example",
            policy,
        )
        return initial, default_executor_result, ip_literal_safe, overflow_safe

    try:
        initial, default_executor_result, ip_literal_safe, overflow_safe = anyio.run(exercise)
        assert initial == [False] * limit
        assert default_executor_result == "responsive"
        assert ip_literal_safe is True
        assert overflow_safe is False
        assert extra_called is False
    finally:
        release.set()
        assert all_finished.wait(timeout=5)

    assert anyio.run(
        url_safety.is_safe_crawl_url_async,
        "https://recovered.example",
        _policy(dns_lookup_timeout_s=1.0),
    ) is True
