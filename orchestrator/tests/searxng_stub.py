import asyncio
import json
import logging
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from itertools import pairwise

import httpx

from orchestrator.clients.searxng_client import SearxngDiscovery
from orchestrator.observability import JsonFormatter

NEVER = float("inf")
CLOCK_TOLERANCE_S = 0.01
QUESTION = "how do heat pumps work in cold climates"


def web_result(url: str, title: str = "", content: str = "") -> dict[str, str]:
    return {"url": url, "title": title, "content": content}


def on_topic(source: str, query: str, count: int) -> list[dict[str, str]]:
    slug = "-".join(query.split())
    return [
        web_result(f"https://{source}-{index}.test/{slug}", f"{query} {index}")
        for index in range(count)
    ]


def off_topic(source: str, count: int = 10) -> list[dict[str, str]]:
    return [
        web_result(
            f"https://{source}.test/recipe/{index}",
            f"Sponge cake {index}",
            "Butter, flour and three eggs.",
        )
        for index in range(count)
    ]


def urls_of(results: Iterable[Mapping[str, str]]) -> set[str]:
    return {result["url"] for result in results}


@dataclass
class StubbedEngine:
    count: int = 5
    seconds: float = 1.0
    failure: str | None = None
    results: list[dict[str, str]] | None = None
    time_range_support: bool = False

    def answer(self, name: str, query: str) -> list[dict[str, str]]:
        if self.failure is not None:
            return []
        return on_topic(name, query, self.count) if self.results is None else self.results


@dataclass
class SearxngRequest:
    query: str
    sources: tuple[str, ...]
    time_range: str | None
    started_at: float
    ended_at: float = NEVER


@dataclass
class StubbedSearxng:
    engines: dict[str, StubbedEngine] = field(
        default_factory=lambda: {
            "mwmbl": StubbedEngine(),
            "keenable": StubbedEngine(),
            "duckduckgo": StubbedEngine(time_range_support=True),
            "yahoo": StubbedEngine(time_range_support=True),
            "seznam": StubbedEngine(),
            "bing": StubbedEngine(),
            "stackoverflow": StubbedEngine(),
            "github": StubbedEngine(),
            "mdn": StubbedEngine(),
            "arxiv": StubbedEngine(),
            "wikipedia": StubbedEngine(),
        }
    )
    is_down: bool = False
    config_answer: httpx.Response | None = None
    refused_queries: set[str] = field(default_factory=set)
    malformed_queries: set[str] = field(default_factory=set)
    requests: list[SearxngRequest] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.paths.append(request.url.path)
        if self.is_down:
            raise httpx.ConnectError("connection refused", request=request)
        if request.url.path == "/config":
            return self._config()
        if request.url.path == "/search":
            return await self._search(request.url.params)
        return httpx.Response(404)

    def _config(self) -> httpx.Response:
        if self.config_answer is not None:
            return self.config_answer
        entries = [
            {"name": name, "enabled": True, "time_range_support": engine.time_range_support}
            for name, engine in self.engines.items()
        ]
        return httpx.Response(200, json={"engines": entries})

    async def _search(self, params: httpx.QueryParams) -> httpx.Response:
        names = tuple(name for name in params.get("engines", "").split(",") if name)
        self._record_what_would_ask_every_engine(names)
        request = SearxngRequest(params["q"], names, params.get("time_range"), time.monotonic())
        self.requests.append(request)
        asked = {name: self.engines[name] for name in names if name in self.engines}
        try:
            seconds = max((engine.seconds for engine in asked.values()), default=0)
            await (asyncio.Event().wait() if seconds == NEVER else asyncio.sleep(seconds))
        finally:
            request.ended_at = time.monotonic()
        if request.query in self.refused_queries:
            return httpx.Response(500)
        if request.query in self.malformed_queries:
            return httpx.Response(200, text="<html>rate limited</html>")
        return httpx.Response(
            200,
            json={
                "results": self._merged(asked, request.query),
                "unresponsive_engines": [
                    [name, engine.failure]
                    for name, engine in asked.items()
                    if engine.failure is not None
                ],
            },
        )

    def _record_what_would_ask_every_engine(self, names: tuple[str, ...]) -> None:
        if not names:
            self.violations.append("a request named no engine")
        self.violations.extend(
            f"a request named {name}, which /config does not list"
            for name in names
            if name not in self.engines
        )

    @staticmethod
    def _merged(asked: Mapping[str, StubbedEngine], query: str) -> list[dict[str, object]]:
        merged: dict[str, dict] = {}
        for name, engine in asked.items():
            for position, result in enumerate(engine.answer(name, query), start=1):
                item = merged.setdefault(
                    result["url"],
                    {**result, "engine": name, "engines": [], "positions": [], "score": 0.0},
                )
                item["engines"].append(name)
                item["positions"].append(position)
                item["score"] += 1 / position
        return sorted(merged.values(), key=lambda item: -item["score"])

    def asked_sources(self) -> list[set[str]]:
        return [set(request.sources) for request in self.requests]


def searxng_discovery(
    searxng: StubbedSearxng,
    *,
    config_cache_ttl_s: float = 5.0,
    **options: object,
) -> SearxngDiscovery:
    return SearxngDiscovery(
        "http://searxng:8080",
        config_cache_ttl_s=config_cache_ttl_s,
        client=httpx.AsyncClient(transport=httpx.MockTransport(searxng)),
        **options,
    )


def assert_paced(requests: Iterable[SearxngRequest], pauses_s: Mapping[str, float]) -> None:
    by_source: dict[str, list[SearxngRequest]] = {}
    for request in sorted(requests, key=lambda item: item.started_at):
        for source in request.sources:
            by_source.setdefault(source, []).append(request)
    for source, asked in by_source.items():
        for earlier, later in pairwise(asked):
            gap_s = later.started_at - earlier.ended_at
            assert gap_s >= pauses_s[source] - CLOCK_TOLERANCE_S, (source, earlier, later)


def log_lines(records: Iterable[logging.LogRecord], event: str) -> list[dict[str, object]]:
    return [
        json.loads(JsonFormatter().format(record))
        for record in records
        if getattr(record, "event", None) == event
    ]
