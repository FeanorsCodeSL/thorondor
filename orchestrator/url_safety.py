"""Impure URL safety checks for crawl candidates."""
import asyncio
from collections import deque
from collections.abc import Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
import ipaddress
import math
import socket
import threading
from urllib.parse import urlparse

from .types import DiscoveryResult


IP_CATEGORY_CHECKS = {
    "loopback": lambda ip: ip.is_loopback,
    "link_local": lambda ip: ip.is_link_local,
    "private": lambda ip: ip.is_private,
    "reserved": lambda ip: ip.is_reserved,
    "multicast": lambda ip: ip.is_multicast,
    "unspecified": lambda ip: ip.is_unspecified,
}
MAX_URL_SAFETY_CONCURRENCY = 20


@dataclass(frozen=True)
class UrlSafetyPolicy:
    blocked_ip_categories: set[str]
    blocked_special_ips: set[ipaddress.IPv4Address | ipaddress.IPv6Address]
    nat64_networks: list[ipaddress.IPv6Network]
    six_to_four_networks: list[ipaddress.IPv6Network]
    ipv4_compat_networks: list[ipaddress.IPv6Network]
    dns_lookup_timeout_s: float

    def __post_init__(self) -> None:
        invalid_categories = self.blocked_ip_categories - set(IP_CATEGORY_CHECKS)
        if invalid_categories:
            names = ", ".join(sorted(invalid_categories))
            raise RuntimeError(f"URL_SAFETY_BLOCKED_IP_CATEGORIES contains unsupported categories: {names}")
        if (
            isinstance(self.dns_lookup_timeout_s, bool)
            or not math.isfinite(self.dns_lookup_timeout_s)
            or self.dns_lookup_timeout_s <= 0
        ):
            raise RuntimeError("DNS_LOOKUP_TIMEOUT_S must be a finite number > 0")


class _PermitWaiter:
    __slots__ = ("loop", "future", "granted", "abandoned")

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.future: asyncio.Future[None] = loop.create_future()
        self.granted = False
        self.abandoned = False


class _TrackedExecutor:
    def __init__(
        self,
        executor: ThreadPoolExecutor,
        on_done: object,
    ) -> None:
        self._executor = executor
        self._on_done = on_done

    def submit(self, fn, /, *args, **kwargs) -> Future[object]:
        cf_future = self._executor.submit(fn, *args, **kwargs)
        cf_future.add_done_callback(self._on_done)
        return cf_future


class _DnsLookupPool:
    def __init__(self, max_workers: int) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="url-safety-dns",
        )
        self._tracked_executor = _TrackedExecutor(
            self._executor,
            self._release_on_done,
        )
        self._lock = threading.Lock()
        self._available = max_workers
        self._waiters: deque[_PermitWaiter] = deque()

    async def _acquire(self) -> None:
        loop = asyncio.get_running_loop()
        with self._lock:
            if self._available > 0:
                self._available -= 1
                return
            waiter = _PermitWaiter(loop)
            self._waiters.append(waiter)
        try:
            await waiter.future
        except BaseException:
            release_now = False
            with self._lock:
                if waiter.granted:
                    release_now = True
                else:
                    waiter.abandoned = True
            if release_now:
                self.release()
            raise

    def _resolve_waiter(self, waiter: _PermitWaiter) -> None:
        if not waiter.future.done():
            waiter.future.set_result(None)

    def release(self) -> None:
        while True:
            with self._lock:
                while self._waiters:
                    waiter = self._waiters.popleft()
                    if waiter.abandoned or waiter.loop.is_closed():
                        continue
                    waiter.granted = True
                    break
                else:
                    self._available += 1
                    return
            try:
                waiter.loop.call_soon_threadsafe(self._resolve_waiter, waiter)
                return
            except RuntimeError:
                with self._lock:
                    waiter.granted = False
                    waiter.abandoned = True

    def _release_on_done(self, _future: Future[object]) -> None:
        self.release()

    async def resolve(
        self,
        host: str,
    ) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
        await self._acquire()
        loop = asyncio.get_running_loop()
        try:
            future = loop.run_in_executor(
                self._tracked_executor,
                resolve_host_ips,
                host,
            )
        except BaseException:
            self.release()
            raise
        return await future


_DNS_POOL = _DnsLookupPool(MAX_URL_SAFETY_CONCURRENCY)


def filter_safe_discovery_results(
    results: Iterable[DiscoveryResult],
    policy: UrlSafetyPolicy,
) -> list[DiscoveryResult]:
    return [result for result in results if is_safe_crawl_url(result.url, policy)]


async def filter_safe_discovery_results_async(
    results: Iterable[DiscoveryResult],
    policy: UrlSafetyPolicy,
    max_concurrency: int,
) -> list[DiscoveryResult]:
    candidates = list(results)
    if not candidates or max_concurrency < 1:
        return []
    safe = [False] * len(candidates)
    next_index = 0

    async def worker() -> None:
        nonlocal next_index
        while next_index < len(candidates):
            index = next_index
            next_index += 1
            safe[index] = await is_safe_crawl_url_async(candidates[index].url, policy)

    worker_count = min(len(candidates), max_concurrency, MAX_URL_SAFETY_CONCURRENCY)
    await asyncio.gather(*(worker() for _ in range(worker_count)))
    return [result for result, is_safe in zip(candidates, safe) if is_safe]


def _parse_url_host(url: str) -> str | None:
    try:
        parsed = urlparse(url)
    except Exception:
        return None
    if parsed.scheme not in {"http", "https"}:
        return None
    return parsed.hostname or None


def is_safe_crawl_url(url: str, policy: UrlSafetyPolicy) -> bool:
    host = _parse_url_host(url)
    if host is None:
        return False

    literal = parse_ip_literal(host)
    if literal is not None:
        return _is_safe_ip(literal, policy)

    try:
        resolved = resolve_host_ips(host)
    except Exception:
        return False

    return bool(resolved) and all(_is_safe_ip(ip, policy) for ip in resolved)


async def is_safe_crawl_url_async(url: str, policy: UrlSafetyPolicy) -> bool:
    host = _parse_url_host(url)
    if host is None:
        return False

    literal = parse_ip_literal(host)
    if literal is not None:
        return _is_safe_ip(literal, policy)

    try:
        async with asyncio.timeout(policy.dns_lookup_timeout_s):
            resolved = await _DNS_POOL.resolve(host)
    except Exception:
        return False

    return bool(resolved) and all(_is_safe_ip(ip, policy) for ip in resolved)


def resolve_host_ips(host: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    addresses = []
    for family, _, _, _, sockaddr in socket.getaddrinfo(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM):
        if family not in {socket.AF_INET, socket.AF_INET6}:
            continue
        addresses.append(ipaddress.ip_address(sockaddr[0]))
    return addresses


def parse_ip_literal(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    normalized = host.rstrip(".")
    try:
        return ipaddress.ip_address(normalized)
    except ValueError:
        pass

    return _parse_legacy_ipv4_literal(normalized)


def _parse_legacy_ipv4_literal(host: str) -> ipaddress.IPv4Address | None:
    parts = host.split(".")
    if not 1 <= len(parts) <= 4 or any(part == "" for part in parts):
        return None

    try:
        values = [_parse_ipv4_component(part) for part in parts]
    except ValueError:
        return None

    if len(values) == 1:
        return _ipv4_from_int(values[0], 32)

    if any(value > 255 for value in values[:-1]):
        return None

    last_bits = 8 * (5 - len(values))
    if _ipv4_from_int(values[-1], last_bits) is None:
        return None

    total = 0
    for value in values[:-1]:
        total = (total << 8) | value
    total = (total << last_bits) | values[-1]
    return ipaddress.IPv4Address(total)


def _parse_ipv4_component(part: str) -> int:
    lower = part.lower()
    if lower.startswith("0x"):
        return int(lower, 16)
    if len(lower) > 1 and lower.startswith("0"):
        return int(lower, 8)
    return int(lower, 10)


def _ipv4_from_int(value: int, bits: int) -> ipaddress.IPv4Address | None:
    if value < 0 or value >= (1 << bits):
        return None
    return ipaddress.IPv4Address(value)


def _is_safe_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, policy: UrlSafetyPolicy) -> bool:
    return all(_is_safe_ip_candidate(candidate, policy) for candidate in _expand_ip_candidates(ip, policy))


def _expand_ip_candidates(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    policy: UrlSafetyPolicy,
) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    candidates: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = [ip]
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            candidates.append(ip.ipv4_mapped)
        elif any(ip in network for network in policy.nat64_networks + policy.ipv4_compat_networks):
            candidates.append(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
        elif any(ip in network for network in policy.six_to_four_networks):
            candidates.append(ipaddress.IPv4Address((int(ip) >> 80) & 0xFFFFFFFF))
    return candidates


def _is_safe_ip_candidate(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    policy: UrlSafetyPolicy,
) -> bool:
    if ip in policy.blocked_special_ips:
        return False
    return not any(IP_CATEGORY_CHECKS[category](ip) for category in policy.blocked_ip_categories)
