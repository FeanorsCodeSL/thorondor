import logging

import anyio
import httpx
import pytest

from orchestrator.clients.searxng_client import DiscoveryUnavailable, SearxngDiscovery
from orchestrator.observability import reset_request_id, set_request_id
from orchestrator.tests.searxng_stub import (
    StubbedEngine,
    StubbedSearxng,
    log_lines,
    searxng_discovery,
)

SOURCES = ("engine-a", "engine-b", "engine-c")


def search(answer, query="q", sources=SOURCES, freshness=None):
    transport = httpx.MockTransport(answer if callable(answer) else lambda _request: answer)
    discovery = SearxngDiscovery(
        "http://searxng:8080",
        config_cache_ttl_s=5.0,
        client=httpx.AsyncClient(transport=transport),
    )
    return anyio.run(discovery.search, query, sources, freshness)


def results(*items):
    return httpx.Response(200, json={"results": list(items)})


def test_parses_searxng_json_and_freshness():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return results(
            {
                "title": "T",
                "url": "https://a.test",
                "content": "snip",
                "engine": "engine-a",
                "score": 1.0,
                "publishedDate": "2026-08-04T10:15:00Z",
            }
        )

    out = search(handler, freshness="week")

    assert out.results[0].url == "https://a.test" and out.results[0].engine == "engine-a"
    assert out.results[0].published_at == "2026-08-04T10:15:00Z"
    assert out.unresponsive_engines == []
    assert seen == {
        "q": "q",
        "format": "json",
        "engines": "engine-a,engine-b,engine-c",
        "time_range": "week",
    }


def test_search_without_sources_sends_no_request():
    searxng = StubbedSearxng()

    out = anyio.run(searxng_discovery(searxng).search, "q", (), None)

    assert out.results == []
    assert "/search" not in searxng.paths


def test_results_of_an_engine_that_was_not_asked_are_dropped():
    out = search(
        results(
            {"url": "https://asked.test", "engine": "engine-a", "engines": ["engine-a"]},
            {"url": "https://other.test", "engine": "google", "engines": ["google"]},
            {
                "url": "https://both.test",
                "engine": "google",
                "engines": ["google", "engine-b"],
                "positions": [1, 4],
            },
        )
    )

    assert {
        item.url: [(source.engine, source.position) for source in item.contributions]
        for item in out.results
    } == {
        "https://asked.test": [("engine-a", None)],
        "https://both.test": [("engine-b", 4)],
    }


@pytest.mark.parametrize(
    ("query", "sent"),
    [
        ("!ddg python", "ddg python"),
        ("css !important order", "css important order"),
        ("bash !! history", "bash  history"),
        ("!!g python", "g python"),
        (":es museo", "es museo"),
        ("why I <3 rust", "why I 3 rust"),
        ("is a!b or c:d <= e ?", "is a!b or c:d <= e ?"),
        ("!!", "!!"),
    ],
)
def test_query_cannot_change_which_engines_searxng_asks(query, sent):
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return results({"url": "https://a.test", "engine": "engine-a"})

    out = search(handler, query=query)

    assert seen["q"] == sent
    assert out.results[0].contributions[0].subquery == query


def test_non_200_raises():
    with pytest.raises(DiscoveryUnavailable):
        search(httpx.Response(500, json={}))


def test_transport_failure_does_not_expose_internal_url_or_query():
    def handler(request):
        raise httpx.ConnectError(f"failed to connect to {request.url}", request=request)

    with pytest.raises(DiscoveryUnavailable) as exc:
        search(handler, query="secret query")

    assert str(exc.value) == "transport_error"
    assert "secret" not in str(exc.value)
    assert "searxng" not in str(exc.value)


@pytest.mark.parametrize(
    "address", ["https://[half/page", "https://a.test:port/page", "https://a\u2100.test/"]
)
def test_result_with_an_address_that_cannot_be_read_is_left_out(address):
    outcome = search(
        results(
            {"url": "https://a.test/1", "engine": "engine-a"},
            {"url": address, "engine": "engine-a"},
            {"url": "https://a.test/2", "engine": "engine-a"},
        )
    )

    assert [result.url for result in outcome.results] == ["https://a.test/1", "https://a.test/2"]


def test_zero_scores_fall_back_to_rank_order():
    out = search(
        results(
            {"title": "first", "url": "https://first.test", "engine": "engine-a", "score": 0},
            {"title": "second", "url": "https://second.test", "engine": "engine-a", "score": 0},
            {"title": "third", "url": "https://third.test", "engine": "engine-a", "score": 0},
        )
    )

    assert [item.url for item in out.results] == [
        "https://first.test",
        "https://second.test",
        "https://third.test",
    ]
    assert [item.score for item in out.results] == [1.0, 0.5, 1 / 3]


def test_parses_unresponsive_engines():
    out = search(
        httpx.Response(
            200,
            json={
                "results": [
                    {"title": "T", "url": "https://a.test", "engine": "engine-a", "score": 1.0}
                ],
                "unresponsive_engines": [
                    ["engine-b", "access denied"],
                    ["engine-c", "Suspended: CAPTCHA"],
                ],
            },
        )
    )

    assert [(item.engine, item.reason) for item in out.unresponsive_engines] == [
        ("engine-b", "access denied"),
        ("engine-c", "Suspended: CAPTCHA"),
    ]


def test_parses_plural_engines_positions_and_subquery_contributions():
    out = search(
        results(
            {
                "title": "T",
                "url": "https://a.test",
                "engine": "engine-a",
                "engines": ["engine-a", "engine-b"],
                "positions": [1, 3],
                "score": 0.91,
            }
        ),
        query="query one",
    )

    assert [
        (item.subquery, item.engine, item.position, item.score)
        for item in out.results[0].contributions
    ] == [
        ("query one", "engine-a", 1, 0.91),
        ("query one", "engine-b", 3, 0.91),
    ]


@pytest.mark.parametrize(
    ("engines", "positions", "contributions"),
    [
        (
            ["engine-a", "engine-b", "engine-c"],
            {"positions": [1, -1, 3]},
            [("engine-a", 1), ("engine-b", None), ("engine-c", 3)],
        ),
        (["engine-a", "engine-b"], {}, [("engine-a", None), ("engine-b", None)]),
        (["engine-a", "engine-a"], {"positions": [1, 2]}, [("engine-a", 1)]),
    ],
    ids=["invalid position", "no positions", "engine named twice"],
)
def test_positions_stay_with_their_engine(engines, positions, contributions):
    out = search(
        results(
            {"title": "T", "url": "https://a.test", "engines": engines, "score": 0.91, **positions}
        )
    )

    assert [(item.engine, item.position) for item in out.results[0].contributions] == contributions


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>upstream error</html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"results": {"bad": "shape"}}),
        httpx.Response(
            200,
            json={"results": [{"url": "https://a.test", "engine": "engine-a", "score": "high"}]},
        ),
    ],
)
def test_malformed_success_response_raises_closed_reason(response):
    with pytest.raises(DiscoveryUnavailable, match="malformed_response"):
        search(response, query="secret query")


def ask_config(discovery, names, freshness=None):
    return anyio.run(discovery.known_sources, names, freshness)


def test_known_sources_are_the_names_that_config_lists_in_the_given_order():
    searxng = StubbedSearxng(
        {"bing": StubbedEngine(), "google": StubbedEngine(), "yahoo": StubbedEngine()}
    )

    known = ask_config(searxng_discovery(searxng), ["yahoo", "duckduckgo", "bing"])

    assert list(known) == ["yahoo", "bing"]


def test_known_sources_with_freshness_support_a_time_range():
    searxng = StubbedSearxng(
        {"bing": StubbedEngine(), "yahoo": StubbedEngine(time_range_support=True)}
    )

    assert list(ask_config(searxng_discovery(searxng), ["bing", "yahoo"], "day")) == ["yahoo"]


def test_source_without_time_range_support_is_not_logged_as_missing(caplog):
    caplog.set_level(logging.INFO)

    ask_config(searxng_discovery(StubbedSearxng()), ["bing", "yahoo"], "day")

    assert log_lines(caplog.records, "discovery_source_missing") == []


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx.Response(503), "upstream_status_error"),
        (httpx.Response(200, text="starting"), "malformed_response"),
        (httpx.Response(200, json={"engines": [{"enabled": True}]}), "malformed_response"),
    ],
    ids=["status", "no JSON", "entry without a name"],
)
def test_unusable_config_raises_closed_reason(answer, reason):
    with pytest.raises(DiscoveryUnavailable, match=reason):
        ask_config(searxng_discovery(StubbedSearxng(config_answer=answer)), ["bing"])


def test_unreachable_config_raises_closed_reason():
    with pytest.raises(DiscoveryUnavailable, match="transport_error"):
        ask_config(searxng_discovery(StubbedSearxng(is_down=True)), ["bing"])


def test_every_request_carries_the_key_the_client_address_and_the_request_id():
    seen = {}

    def handler(request):
        seen[request.url.path] = (
            request.headers.get("authorization"),
            request.headers.get("x-real-ip"),
            request.headers.get("x-request-id"),
        )
        return httpx.Response(200, json={"results": [], "engines": []})

    discovery = SearxngDiscovery(
        "http://searxng:8080",
        config_cache_ttl_s=5.0,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        api_key="secret",
    )

    async def exercise():
        await discovery.known_sources(SOURCES)
        await discovery.search("q", SOURCES)

    token = set_request_id("req-101")
    try:
        anyio.run(exercise)
    finally:
        reset_request_id(token)

    expected = ("Bearer secret", "127.0.0.1", "req-101")
    assert seen == {"/config": expected, "/search": expected}


@pytest.mark.parametrize("bad_ttl", [-0.1, float("nan"), float("inf"), float("-inf"), True])
def test_searxng_discovery_rejects_invalid_config_cache_ttl(bad_ttl):
    with pytest.raises(ValueError, match="config_cache_ttl_s"):
        SearxngDiscovery("http://searxng:8080", config_cache_ttl_s=bad_ttl)


def test_known_sources_caches_successful_config_until_ttl_expires_or_refreshed():
    import asyncio

    from orchestrator.tests.virtual_time import run_in_virtual_time

    searxng = StubbedSearxng(
        {"bing": StubbedEngine(), "yahoo": StubbedEngine(time_range_support=True)}
    )
    discovery = searxng_discovery(searxng, config_cache_ttl_s=5.0)

    async def scenario():
        first = await discovery.known_sources(["bing", "yahoo"])
        await asyncio.sleep(4.0)
        second = await discovery.known_sources(["bing", "yahoo"], freshness="day")
        await asyncio.sleep(1.5)
        del searxng.engines["bing"]
        third = await discovery.known_sources(["bing", "yahoo"])
        del searxng.engines["yahoo"]
        cached = await discovery.known_sources(["bing", "yahoo"])
        refreshed = await discovery.known_sources(["bing", "yahoo"], refresh=True)
        return first, second, third, cached, refreshed

    (first, second, third, cached, refreshed), _ = run_in_virtual_time(scenario)

    assert first == ("bing", "yahoo")
    assert second == ("yahoo",)
    assert third == ("yahoo",)
    assert cached == ("yahoo",)
    assert refreshed == ()
    assert searxng.paths.count("/config") == 3


def test_known_sources_with_zero_ttl_disables_caching():
    from orchestrator.tests.virtual_time import run_in_virtual_time

    searxng = StubbedSearxng({"bing": StubbedEngine()})
    discovery = searxng_discovery(searxng, config_cache_ttl_s=0.0)

    async def scenario():
        await discovery.known_sources(["bing"])
        await discovery.known_sources(["bing"])

    run_in_virtual_time(scenario)

    assert searxng.paths.count("/config") == 2


@pytest.mark.parametrize(
    "bad_answer",
    [httpx.Response(503), httpx.Response(200, text="not json")],
    ids=("non-200", "malformed"),
)
def test_failed_config_responses_are_never_cached(bad_answer):
    from orchestrator.tests.virtual_time import run_in_virtual_time

    searxng = StubbedSearxng({"bing": StubbedEngine()}, config_answer=bad_answer)
    discovery = searxng_discovery(searxng, config_cache_ttl_s=5.0)

    async def scenario():
        with pytest.raises(DiscoveryUnavailable):
            await discovery.known_sources(["bing"])
        searxng.config_answer = None
        return await discovery.known_sources(["bing"])

    recovered, _ = run_in_virtual_time(scenario)

    assert recovered == ("bing",)
    assert searxng.paths.count("/config") == 2


def test_failed_refresh_clears_stale_config_cache():
    from orchestrator.tests.virtual_time import run_in_virtual_time

    searxng = StubbedSearxng({"bing": StubbedEngine()})
    discovery = searxng_discovery(searxng, config_cache_ttl_s=5.0)

    async def scenario():
        assert await discovery.known_sources(["bing"]) == ("bing",)
        searxng.config_answer = httpx.Response(503)
        with pytest.raises(DiscoveryUnavailable):
            await discovery.known_sources(["bing"], refresh=True)
        searxng.config_answer = None
        return await discovery.known_sources(["bing"])

    recovered, _ = run_in_virtual_time(scenario)

    assert recovered == ("bing",)
    assert searxng.paths.count("/config") == 3
