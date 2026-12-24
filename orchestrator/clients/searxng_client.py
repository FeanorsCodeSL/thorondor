"""SearXNG discovery client."""
import asyncio
import logging
import math
import re
from collections.abc import Sequence

import httpx

from ..normalize import is_readable_address
from ..observability import request_id_headers
from ..types import DiscoveryContribution, DiscoveryEngineFailure, DiscoveryOutcome, DiscoveryResult


class DiscoveryUnavailable(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


SEARXNG_INTERNAL_HEADERS = {"X-Real-IP": "127.0.0.1"}
SEARXNG_COMMAND_MARKS = re.compile(r"(?<!\S)(?:[!:<]+(?=\w)|!!(?!\S))")

logger = logging.getLogger(__name__)


def _without_commands(subquery: str) -> str:
    return SEARXNG_COMMAND_MARKS.sub("", subquery).strip() or subquery


def _search_params(
    subquery: str,
    sources: Sequence[str],
    freshness: str | None,
) -> dict[str, str]:
    params = {"q": _without_commands(subquery), "format": "json", "engines": ",".join(sources)}
    if freshness:
        params["time_range"] = freshness
    return params


def _search_headers(api_key: str | None) -> dict[str, str]:
    headers = dict(SEARXNG_INTERNAL_HEADERS)
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return request_id_headers(headers)


def _engines(item: dict[str, object]) -> list[str]:
    plural = item.get("engines")
    if plural is not None:
        if not isinstance(plural, list):
            raise ValueError("engines must be a list")
        if any(not isinstance(engine, str) for engine in plural):
            raise ValueError("engines must contain strings")
        engines = [engine.strip() for engine in plural if engine.strip()]
        if engines:
            return engines[:16]
    singular_value = item.get("engine")
    if singular_value is not None and not isinstance(singular_value, str):
        raise ValueError("engine must be a string")
    singular = (singular_value or "").strip()
    return [singular] if singular else []


def _positions(item: dict[str, object]) -> list[int | None]:
    plural = item.get("positions")
    if plural is None:
        return []
    if not isinstance(plural, list):
        raise ValueError("positions must be a list")
    return [
        value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None
        for value in plural[:16]
    ]


def _text(item: dict[str, object], key: str, default: str = "") -> str:
    value = item.get(key)
    if value is None:
        return default
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _score(item: dict[str, object], rank: int) -> float:
    value = item.get("score")
    if value is None or value == 0:
        return 1.0 / (rank + 1)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("score must be numeric")
    score = float(value)
    if not math.isfinite(score):
        raise ValueError("score must be finite")
    return score if score > 0.0 else 1.0 / (rank + 1)


def _contributions(
    engines: list[str],
    positions: list[int | None],
    subquery: str,
    score: float,
    sources: Sequence[str],
) -> tuple[DiscoveryContribution, ...]:
    contributions = []
    seen = set()
    for index, engine in enumerate(engines):
        if engine in seen or engine not in sources:
            continue
        seen.add(engine)
        contributions.append(
            DiscoveryContribution(
                subquery=subquery,
                engine=engine,
                position=positions[index] if index < len(positions) else None,
                score=score,
            )
        )
    return tuple(contributions)


def _parse_results(
    payload: object,
    subquery: str,
    sources: Sequence[str],
) -> list[DiscoveryResult]:
    if not isinstance(payload, dict):
        raise ValueError("response must be an object")
    raw_results = payload.get("results", [])
    if not isinstance(raw_results, list):
        raise ValueError("results must be a list")
    results = []
    for rank, item in enumerate(raw_results):
        if not isinstance(item, dict):
            raise ValueError("result must be an object")
        score = _score(item, rank)
        engines = _engines(item)
        positions = _positions(item)
        contributions = _contributions(engines, positions, subquery, score, sources)
        url = _text(item, "url")
        published_at = item.get("publishedDate")
        if published_at is not None and not isinstance(published_at, str):
            raise ValueError("publishedDate must be a string")
        engine = _text(item, "engine")
        if not contributions:
            continue
        results.append(
            DiscoveryResult(
                title=_text(item, "title", url) or url,
                url=url,
                snippet=_text(item, "content"),
                engine=engine if engine in sources else contributions[0].engine,
                score=score,
                published_at=published_at,
                contributions=contributions,
            )
        )
    return [result for result in results if result.url and is_readable_address(result.url)]


def _parse_failures(payload: object) -> list[DiscoveryEngineFailure]:
    if not isinstance(payload, dict):
        raise ValueError("response must be an object")
    raw_failures = payload.get("unresponsive_engines", [])
    if not isinstance(raw_failures, list):
        raise ValueError("unresponsive_engines must be a list")
    failures = []
    for item in raw_failures:
        if not isinstance(item, (list, tuple)) or not item:
            continue
        engine = str(item[0]).strip()
        reason = str(item[1]).strip() if len(item) > 1 else "unresponsive"
        if engine:
            failures.append(DiscoveryEngineFailure(engine, reason))
    return failures


def _parse_time_range_support(payload: dict[str, list[dict[str, object]]]) -> dict[str, bool]:
    return {
        str(entry["name"]): entry.get("time_range_support") is True
        for entry in payload["engines"]
    }


class SearxngDiscovery:
    def __init__(
        self,
        base_url: str,
        *,
        config_cache_ttl_s: float,
        client: httpx.AsyncClient | None = None,
        api_key: str | None = None,
        timeout_s: float = 20.0,
    ) -> None:
        if (
            isinstance(config_cache_ttl_s, bool)
            or not math.isfinite(config_cache_ttl_s)
            or config_cache_ttl_s < 0
        ):
            raise ValueError("config_cache_ttl_s must be a finite number >= 0")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.config_cache_ttl_s = float(config_cache_ttl_s)
        self._client = client or httpx.AsyncClient(
            timeout=timeout_s,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        self._owns_client = client is None
        self._reported_missing: set[str] = set()
        self._cached_time_range_support: dict[str, bool] | None = None
        self._cache_loop: asyncio.AbstractEventLoop | None = None
        self._cache_expires_at: float = 0.0

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def config_cache_is_expired(self) -> bool:
        if self.config_cache_ttl_s <= 0:
            return False
        loop = asyncio.get_running_loop()
        return (
            self._cached_time_range_support is None
            or self._cache_loop is not loop
            or loop.time() >= self._cache_expires_at
        )

    def _clear_config_cache(self) -> None:
        self._cached_time_range_support = None
        self._cache_loop = None
        self._cache_expires_at = 0.0

    async def _time_range_support(self, *, refresh: bool) -> dict[str, bool]:
        loop = asyncio.get_running_loop()
        if (
            not refresh
            and self.config_cache_ttl_s > 0
            and self._cached_time_range_support is not None
            and self._cache_loop is loop
            and loop.time() < self._cache_expires_at
        ):
            return self._cached_time_range_support
        try:
            response = await self._get("/config")
        except Exception:
            self._clear_config_cache()
            raise
        try:
            time_range_support = _parse_time_range_support(response.json())
        except Exception as exc:
            self._clear_config_cache()
            raise DiscoveryUnavailable("malformed_response") from exc
        if self.config_cache_ttl_s > 0:
            self._cached_time_range_support = time_range_support
            self._cache_loop = loop
            self._cache_expires_at = loop.time() + self.config_cache_ttl_s
        else:
            self._clear_config_cache()
        return time_range_support

    async def known_sources(
        self,
        names: Sequence[str],
        freshness: str | None = None,
        *,
        refresh: bool = False,
    ) -> tuple[str, ...]:
        time_range_support = await self._time_range_support(refresh=refresh)
        self._report_missing([name for name in names if name not in time_range_support])
        return tuple(
            name
            for name in names
            if name in time_range_support and (freshness is None or time_range_support[name])
        )

    async def search(
        self,
        subquery: str,
        sources: Sequence[str],
        freshness: str | None = None,
    ) -> DiscoveryOutcome:
        if not sources:
            return DiscoveryOutcome([], [])
        response = await self._get("/search", _search_params(subquery, sources, freshness))
        try:
            payload = response.json()
            return DiscoveryOutcome(
                _parse_results(payload, subquery, sources), _parse_failures(payload)
            )
        except Exception as exc:
            raise DiscoveryUnavailable("malformed_response") from exc

    async def _get(self, path: str, params: dict[str, str] | None = None) -> httpx.Response:
        try:
            response = await self._client.get(
                f"{self.base_url}{path}",
                params=params,
                headers=_search_headers(self.api_key),
            )
        except httpx.TimeoutException as exc:
            raise DiscoveryUnavailable("timeout") from exc
        except Exception as exc:
            raise DiscoveryUnavailable("transport_error") from exc
        if response.status_code != 200:
            raise DiscoveryUnavailable("upstream_status_error")
        return response

    def _report_missing(self, missing: list[str]) -> None:
        new = [name for name in missing if name not in self._reported_missing]
        if not new:
            return
        self._reported_missing.update(new)
        logger.warning(
            "discovery_source_missing",
            extra={"event": "discovery_source_missing", "sources": new},
        )
