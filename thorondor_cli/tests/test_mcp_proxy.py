import asyncio
import inspect
import json

import httpx
import pytest
from mcp_types import CallToolResult
from orchestrator.tests.virtual_time import run_in_virtual_time
from thorondor_contracts import THORONDOR_VERSION

pytest.importorskip("mcp")
respx = pytest.importorskip("respx")
mcp_proxy = pytest.importorskip("thorondor_cli.mcp_proxy")

SITE_URL = "https://a.test/article"
TOOL_CALLS = {
    "search": {"query": "x"},
    "fetch": {"urls": [SITE_URL]},
    "map": {"url": SITE_URL},
    "crawl": {"url": SITE_URL},
}
ROUTE_DEADLINE_KEYS = {
    "search": "SEARCH_ROUTE_DEADLINE_S",
    "fetch": "FETCH_ROUTE_DEADLINE_S",
    "map": "MAP_ROUTE_DEADLINE_S",
    "crawl": "SITE_CRAWL_ROUTE_DEADLINE_S",
}
RELAY_MARGIN_S = 10
SHIPPED_ADMISSION_WAIT_S = 30
SHIPPED_ROUTE_DEADLINES_S = {"search": 150, "fetch": 60, "map": 90, "crawl": 120}
SHIPPED_RELAY_TIMEOUTS_S = {
    route: deadline_s + SHIPPED_ADMISSION_WAIT_S + RELAY_MARGIN_S
    for route, deadline_s in SHIPPED_ROUTE_DEADLINES_S.items()
}


def _call_service_that_answers_after(monkeypatch, route: str, answer_after_s: float) -> dict:
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")

    async def answer(request: httpx.Request) -> httpx.Response:
        try:
            async with asyncio.timeout(request.extensions["timeout"]["read"]):
                await asyncio.sleep(answer_after_s)
        except TimeoutError as exc:
            raise httpx.ReadTimeout("no answer in time", request=request) from exc
        return httpx.Response(200, json={"answered_after_s": answer_after_s})

    async def exercise() -> dict:
        with respx.mock:
            respx.post(f"http://thorondor.test/v1/{route}").mock(side_effect=answer)
            result = await mcp_proxy.mcp.call_tool(f"web_{route}", TOOL_CALLS[route])
        return result.structured_content

    result, _ = run_in_virtual_time(exercise)
    return result


@pytest.fixture
def unconfigured_relay(monkeypatch):
    for key in (*ROUTE_DEADLINE_KEYS.values(), "ADMISSION_WAIT_S"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.usefixtures("unconfigured_relay")
@pytest.mark.parametrize("route", SHIPPED_RELAY_TIMEOUTS_S)
def test_relay_accepts_an_answer_after_the_admission_wait_and_the_full_route_time(
    monkeypatch, route
):
    answer_after_s = SHIPPED_RELAY_TIMEOUTS_S[route] - 1

    result = _call_service_that_answers_after(monkeypatch, route, answer_after_s)

    assert result == {"answered_after_s": answer_after_s}


@pytest.mark.usefixtures("unconfigured_relay")
@pytest.mark.parametrize("route", SHIPPED_RELAY_TIMEOUTS_S)
def test_relay_gives_up_ten_seconds_after_the_service_must_have_answered(monkeypatch, route):
    answer_after_s = SHIPPED_RELAY_TIMEOUTS_S[route] + 1

    result = _call_service_that_answers_after(monkeypatch, route, answer_after_s)

    assert result == {"error": "deadline_cancelled", "status_code": 504, "route": route}


@pytest.mark.parametrize("route", ROUTE_DEADLINE_KEYS)
def test_relay_beside_a_service_with_raised_limits_waits_as_long_as_that_service(
    monkeypatch, route
):
    monkeypatch.setenv(ROUTE_DEADLINE_KEYS[route], "300")
    monkeypatch.setenv("ADMISSION_WAIT_S", "60")
    answer_after_s = 300 + 60 + RELAY_MARGIN_S - 1

    result = _call_service_that_answers_after(monkeypatch, route, answer_after_s)

    assert result == {"answered_after_s": answer_after_s}


@respx.mock
def test_relay_without_an_address_calls_the_service_port_of_its_own_machine(monkeypatch):
    monkeypatch.delenv("THORONDOR_BASE_URL", raising=False)
    route = respx.post(url__regex=r"^http://(localhost|127\.0\.0\.1):8080/v1/fetch$").mock(
        return_value=httpx.Response(200, json={"schema_version": "thorondor.fetch.v1"})
    )

    result = asyncio.run(mcp_proxy.web_fetch([SITE_URL]))

    assert route.call_count == 1
    assert result == {"schema_version": "thorondor.fetch.v1"}


@respx.mock
def test_web_search_forwards_non_none_args(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post("http://thorondor.test/v1/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": "x",
                "passages": [],
                "citations": [],
                "stats": {},
                "schema_version": "thorondor.search.v1",
            },
        )
    )

    result = asyncio.run(mcp_proxy.web_search("x", token_budget=10, max_urls=None))

    assert result["query"] == "x"
    assert route.calls.last.request.read() == b'{"query":"x","token_budget":10}'


@respx.mock
def test_web_search_returns_structured_error_on_unreachable(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    respx.post("http://thorondor.test/v1/search").mock(side_effect=httpx.ConnectError("nope"))

    result = asyncio.run(mcp_proxy.web_search("x"))

    assert result["error"] == "thorondor_unreachable"


def test_mcp_proxy_signatures_match_orchestrator():
    pytest.importorskip("orchestrator.mcp_server")
    from orchestrator import mcp_server

    for name in ("web_search", "web_fetch", "web_map", "web_crawl"):
        assert inspect.signature(getattr(mcp_proxy, name)) == inspect.signature(
            getattr(mcp_server, name)
        )


@respx.mock
def test_web_fetch_forwards_capabilities(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post("http://thorondor.test/v1/fetch").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [],
                "stats": {
                    "requested": 0,
                    "succeeded": 0,
                    "failed": 0,
                    "outcomes": [],
                    "elapsed_ms": 0,
                },
                "schema_version": "thorondor.fetch.v1",
            },
        )
    )

    result = asyncio.run(
        mcp_proxy.web_fetch(
            ["https://a.test/article"],
            capabilities=["markdown", "links"],
        )
    )

    assert result["schema_version"] == "thorondor.fetch.v1"
    assert route.calls.last.request.read() == (
        b'{"urls":["https://a.test/article"],"capabilities":["markdown","links"]}'
    )


@respx.mock
def test_web_crawl_forwards_capabilities(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post("http://thorondor.test/v1/crawl").mock(
        return_value=httpx.Response(
            200,
            json={
                "requested_url": "https://a.test/article",
                "outcome": "completed",
                "urls": [],
                "results": [],
                "stats": {},
                "warnings": [],
                "schema_version": "thorondor.crawl.v1",
            },
        )
    )

    asyncio.run(
        mcp_proxy.web_crawl(
            "https://a.test/article",
            capabilities=["markdown"],
        )
    )

    assert route.calls.last.request.read() == (
        b'{"url":"https://a.test/article","capabilities":["markdown"]}'
    )


@respx.mock
def test_web_fetch_preserves_closed_capacity_error(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    respx.post("http://thorondor.test/v1/fetch").mock(
        return_value=httpx.Response(
            429,
            headers={"Retry-After": "2"},
            json={"detail": {"reason": "capacity_unavailable", "route": "fetch"}},
        )
    )

    result = asyncio.run(mcp_proxy.web_fetch(["https://a.test/article"]))

    assert result == {
        "error": "capacity_unavailable",
        "status_code": 429,
        "route": "fetch",
        "retry_after_s": 2,
    }


@respx.mock
def test_stdio_proxy_stops_reading_response_at_shared_byte_limit(monkeypatch):
    class ChunkedBody(httpx.AsyncByteStream):
        def __init__(self):
            self.yielded = 0

        async def __aiter__(self):
            for chunk in (b"x" * 40, b"y" * 40, b"z" * 40):
                self.yielded += 1
                yield chunk

    stream = ChunkedBody()
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    monkeypatch.setattr(mcp_proxy, "DEFAULT_MAX_RESPONSE_BODY_BYTES", 64)
    respx.post("http://thorondor.test/v1/fetch").mock(
        return_value=httpx.Response(200, stream=stream)
    )

    result = asyncio.run(mcp_proxy.web_fetch(["https://a.test/article"]))

    assert result == {"error": "response_body_too_large", "status_code": 502}
    assert stream.yielded == 2


def test_stdio_proxy_uses_configured_response_body_limit(monkeypatch):
    monkeypatch.setenv("MAX_RESPONSE_BODY_BYTES", "4096")

    assert mcp_proxy._max_response_body_bytes() == 4096
    assert mcp_proxy._max_mcp_response_bytes() == 4096


def test_web_fetch_signature_matches_orchestrator():
    pytest.importorskip("orchestrator.mcp_server")
    from orchestrator import mcp_server

    assert inspect.signature(mcp_proxy.web_fetch) == inspect.signature(mcp_server.web_fetch)


@respx.mock
@pytest.mark.parametrize(
    ("tool", "path", "schema_version"),
    [
        (mcp_proxy.web_map, "/v1/map", "thorondor.map.v1"),
        (mcp_proxy.web_crawl, "/v1/crawl", "thorondor.crawl.v1"),
    ],
)
def test_site_tools_forward_non_none_policy(monkeypatch, tool, path, schema_version):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post(f"http://thorondor.test{path}").mock(
        return_value=httpx.Response(
            200,
            json={
                "requested_url": "https://a.test/article",
                "outcome": "completed",
                "urls": [],
                "results": [],
                "stats": {},
                "warnings": [],
                "schema_version": schema_version,
            },
        )
    )

    result = asyncio.run(
        tool(
            "https://a.test/article",
            sitemap="skip",
            max_pages=2,
            include_subdomains=None,
        )
    )

    assert result["schema_version"] == schema_version
    assert route.calls.last.request.read() == (
        b'{"url":"https://a.test/article","sitemap":"skip","max_pages":2}'
    )


def test_site_tool_signatures_match_orchestrator():
    pytest.importorskip("orchestrator.mcp_server")
    from orchestrator import mcp_server

    assert inspect.signature(mcp_proxy.web_map) == inspect.signature(mcp_server.web_map)
    assert inspect.signature(mcp_proxy.web_crawl) == inspect.signature(mcp_server.web_crawl)


def test_web_search_advertises_the_shared_concise_description():
    async def advertised_tool():
        return next(
            tool
            for tool in await mcp_proxy.mcp.list_tools()
            if tool.name == "web_search"
        )

    description = asyncio.run(advertised_tool()).description

    assert description == mcp_proxy.SEARCH_TOOL_DESCRIPTION
    assert len(description) <= 700
    assert "Search the live web and return source-cited evidence passages." in description
    assert "POST /v1/search" not in description
    assert "SearchResponse" not in description


@respx.mock
def test_proxy_identity_annotations_and_structured_result(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post("http://thorondor.test/v1/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": "x",
                "passages": [],
                "citations": [],
                "stats": {},
                "schema_version": "thorondor.search.v1",
            },
        )
    )

    async def exercise():
        return await mcp_proxy.mcp.call_tool("web_search", {"query": "x"})

    result = asyncio.run(exercise())
    tools = {tool.name: tool for tool in asyncio.run(mcp_proxy.mcp.list_tools())}
    annotations = {
        name: tool.annotations.model_dump(by_alias=True, exclude_none=True)
        for name, tool in tools.items()
    }

    assert route.called
    assert mcp_proxy.mcp.version == THORONDOR_VERSION
    assert isinstance(result, CallToolResult)
    assert result.is_error is False
    assert json.loads(result.content[0].text) == result.structured_content
    assert annotations == {
        "web_search": {"readOnlyHint": True, "openWorldHint": True},
        "web_fetch": {"readOnlyHint": True, "openWorldHint": True},
        "web_map": {"readOnlyHint": True, "openWorldHint": True},
        "web_crawl": {"readOnlyHint": True, "openWorldHint": True},
    }


def test_proxy_tool_descriptors_match_orchestrator():
    from orchestrator import mcp_server

    async def descriptors(server):
        return {
            tool.name: tool.model_dump(mode="json", by_alias=True, exclude_none=True)
            for tool in await server.list_tools()
        }

    assert asyncio.run(descriptors(mcp_proxy.mcp)) == asyncio.run(descriptors(mcp_server.mcp))


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("web_search", {"query": "x", "decompose": True}),
        ("web_fetch", {"urls": [SITE_URL], "structured_formats": ["links"]}),
        ("web_fetch", {"urls": [SITE_URL], "extraction_schema": {"type": "object"}}),
        ("web_fetch", {"urls": [SITE_URL], "force_refresh": True}),
        ("web_fetch", {"urls": [SITE_URL], "stale_while_revalidate": True}),
        (
            "web_fetch",
            {
                "urls": [SITE_URL],
                "watch": {"target": {"css": "#price"}, "desired": {"text": "ok"}},
            },
        ),
        ("web_crawl", {"url": SITE_URL, "structured_formats": ["links"]}),
        ("web_crawl", {"url": SITE_URL, "extraction_schema": {"type": "object"}}),
    ],
)
def test_proxy_rejects_removed_arguments(tool, arguments):
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError):
        asyncio.run(mcp_proxy.mcp.call_tool(tool, arguments))


@respx.mock
def test_proxy_preserves_dependency_failure_as_structured_tool_error(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    respx.post("http://thorondor.test/v1/search").mock(
        return_value=httpx.Response(
            503,
            json={
                "detail": {
                    "dependency": "searxng",
                    "reason": "searxng_unavailable",
                }
            },
        )
    )

    result = asyncio.run(mcp_proxy.mcp.call_tool("web_search", {"query": "x"}))

    assert result.is_error is True
    assert result.structured_content == {
        "error": "searxng_unavailable",
        "status_code": 503,
        "dependency": "searxng",
    }


@respx.mock
def test_proxy_validation_and_request_limit_errors_match_orchestrator(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    validation = respx.post("http://thorondor.test/v1/search").mock(
        return_value=httpx.Response(422, json={"detail": [{"loc": ["body"]}]})
    )
    invalid = asyncio.run(
        mcp_proxy.mcp.call_tool(
            "web_search",
            {"query": "x", "max_urls": 999},
        )
    )
    assert validation.called
    assert invalid.structured_content == {"error": "invalid_request", "status_code": 422}

    request_limit = respx.post("http://thorondor.test/v1/fetch").mock(
        return_value=httpx.Response(
            413,
            json={
                "detail": {
                    "reason": "request_body_too_large",
                    "max_bytes": 64,
                }
            }
        )
    )
    oversized = asyncio.run(
        mcp_proxy.mcp.call_tool(
            "web_fetch",
            {"urls": ["https://a.test/" + "x" * 100]},
        )
    )
    assert request_limit.called
    assert oversized.structured_content == {
        "error": "request_body_too_large",
        "status_code": 413,
        "max_bytes": 64,
    }


@respx.mock
def test_proxy_sends_non_ascii_request_without_ascii_size_inflation(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    route = respx.post("http://thorondor.test/v1/fetch").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [],
                "stats": {},
                "schema_version": "thorondor.fetch.v1",
            },
        )
    )

    result = asyncio.run(
        mcp_proxy.mcp.call_tool(
            "web_fetch",
            {"urls": ["https://a.test/" + "é" * 16]},
        )
    )

    assert route.called
    assert result.is_error is False
    assert result.structured_content["schema_version"] == "thorondor.fetch.v1"


def test_stdio_proxy_caller_cancellation_stops_http_request(monkeypatch):
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class BlockingResponse:
        is_error = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def aiter_bytes(self):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
            yield b""

    class BlockingClient:
        def __init__(self, **_kwargs):
            self.is_closed = False

        async def aclose(self):
            self.is_closed = True

        def stream(self, *_args, **_kwargs):
            return BlockingResponse()

    monkeypatch.setattr(mcp_proxy.httpx, "AsyncClient", BlockingClient)

    async def exercise():
        task = asyncio.create_task(
            mcp_proxy.web_fetch(["https://a.test/article"])
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await mcp_proxy.close_http_client()
        assert cancelled.is_set()

    asyncio.run(exercise())


@pytest.mark.usefixtures("unconfigured_relay")
def test_stdio_proxy_reuses_one_http_client_across_routes_and_closes_on_exit(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    created_clients: list[httpx.AsyncClient] = []
    seen_timeouts: list[tuple[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_timeouts.append((request.url.path, request.extensions["timeout"]["read"]))
        return httpx.Response(200, json={"answered": request.url.path})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def client_factory(*_args, **_kwargs):
        client = real_async_client(transport=transport)
        created_clients.append(client)
        return client

    monkeypatch.setattr(mcp_proxy.httpx, "AsyncClient", client_factory)

    async def exercise():
        async with mcp_proxy.mcp._lowlevel_server.lifespan(mcp_proxy.mcp._lowlevel_server):
            results = [
                await mcp_proxy.mcp.call_tool(f"web_{route}", TOOL_CALLS[route])
                for route in ("search", "fetch", "map", "crawl")
            ]
            assert len(created_clients) == 1
            assert created_clients[0].is_closed is False
        return results

    results = asyncio.run(exercise())

    assert len(created_clients) == 1
    assert created_clients[0].is_closed is True
    assert seen_timeouts == [
        ("/v1/search", float(SHIPPED_RELAY_TIMEOUTS_S["search"])),
        ("/v1/fetch", float(SHIPPED_RELAY_TIMEOUTS_S["fetch"])),
        ("/v1/map", float(SHIPPED_RELAY_TIMEOUTS_S["map"])),
        ("/v1/crawl", float(SHIPPED_RELAY_TIMEOUTS_S["crawl"])),
    ]
    assert [result.structured_content for result in results] == [
        {"answered": f"/v1/{route}"} for route in ("search", "fetch", "map", "crawl")
    ]


def test_stdio_proxy_recovers_after_unreachable_error_on_same_client(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    created_clients: list[httpx.AsyncClient] = []
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("backend down", request=request)
        return httpx.Response(200, json={"recovered": True})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def client_factory(*_args, **_kwargs):
        client = real_async_client(transport=transport)
        created_clients.append(client)
        return client

    monkeypatch.setattr(mcp_proxy.httpx, "AsyncClient", client_factory)

    async def exercise():
        async with mcp_proxy.mcp._lowlevel_server.lifespan(mcp_proxy.mcp._lowlevel_server):
            failed = await mcp_proxy.mcp.call_tool("web_search", {"query": "x"})
            recovered = await mcp_proxy.mcp.call_tool("web_fetch", {"urls": [SITE_URL]})
        return failed, recovered

    failed, recovered = asyncio.run(exercise())

    assert len(created_clients) == 1
    assert created_clients[0].is_closed is True
    assert failed.is_error is True
    assert failed.structured_content == {
        "error": "thorondor_unreachable",
        "detail": "ConnectError",
    }
    assert recovered.is_error is False
    assert recovered.structured_content == {"recovered": True}


@respx.mock
def test_stdio_proxy_emits_literal_utf8_in_tool_result_text(monkeypatch):
    monkeypatch.setenv("THORONDOR_BASE_URL", "http://thorondor.test")
    payload = {
        "query": "東京 café",
        "passages": [],
        "citations": [],
        "stats": {},
        "schema_version": "thorondor.search.v1",
    }
    respx.post("http://thorondor.test/v1/search").mock(
        return_value=httpx.Response(200, json=payload)
    )

    result = asyncio.run(mcp_proxy.mcp.call_tool("web_search", {"query": "東京 café"}))

    assert result.is_error is False
    assert "東京 café" in result.content[0].text
    assert "\\u6771" not in result.content[0].text
    assert "\\u00e9" not in result.content[0].text
    assert json.loads(result.content[0].text) == payload
