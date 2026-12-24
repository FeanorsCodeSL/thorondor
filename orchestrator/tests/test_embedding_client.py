import asyncio
import hashlib
import json
import threading

import anyio
import httpx
import numpy as np
import pytest

from orchestrator.chunking.embedding_client import EmbeddingClient
from orchestrator.observability import reset_request_id, set_request_id
from orchestrator.tests.virtual_time import run_in_virtual_time


def _fake_embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[:16]
        out.append((vector / (np.linalg.norm(vector) or 1)).tolist())
    return out


def _embedding_response(texts: list[str], embed=_fake_embed) -> httpx.Response:
    entries = [
        {"index": index, "embedding": vector}
        for index, vector in enumerate(embed(texts))
    ]
    return httpx.Response(200, json={"data": entries[::-1]})


def _client(handler, **overrides) -> tuple[EmbeddingClient, httpx.AsyncClient]:
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    values = {
        "endpoint": "http://h:1",
        "model": "m",
        "batch_size": 64,
        "timeout_s": 60.0,
        "concurrency": 4,
        "client": http_client,
    }
    return EmbeddingClient(**{**values, **overrides}), http_client


def test_batches_and_preserves_order():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append((str(request.url), body["model"], body["input"]))
        return _embedding_response(body["input"])

    async def exercise():
        embedder, http_client = _client(handler, batch_size=2)
        try:
            return await embedder.embed(["a", "bb", "ccc", "dddd", "e"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    out = anyio.run(exercise)

    assert out == _fake_embed(["a", "bb", "ccc", "dddd", "e"])
    assert sorted(call[2] for call in calls) == [["a", "bb"], ["ccc", "dddd"], ["e"]]
    assert {call[0] for call in calls} == {"http://h:1/v1/embeddings"}
    assert {call[1] for call in calls} == {"m"}


def test_embedding_client_spawns_no_background_thread():
    def handler(request: httpx.Request) -> httpx.Response:
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        embedder, http_client = _client(handler)
        try:
            await embedder.embed(["hello"])
            return [thread.name for thread in threading.enumerate()]
        finally:
            await embedder.aclose()
            await http_client.aclose()

    thread_names = anyio.run(exercise)

    assert "embedding" not in thread_names


@pytest.mark.parametrize("concurrency", [1, 4])
def test_simultaneous_texts_share_the_limit_and_keep_their_order_and_request_id(concurrency):
    active = 0
    peak = 0
    calls: list[tuple[str | None, list[str]]] = []
    ready = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        body = json.loads(request.content)
        calls.append((request.headers.get("X-Request-ID"), body["input"]))
        active += 1
        peak = max(peak, active)
        if peak >= concurrency:
            ready.set()
        if concurrency > 1 and not ready.is_set():
            await ready.wait()
        await asyncio.sleep(0)
        active -= 1
        return _embedding_response(body["input"])

    async def exercise():
        embedder, http_client = _client(handler, batch_size=2, concurrency=concurrency)
        texts_by_request = {
            request_id: [f"{request_id} segment {index}" for index in range(10)]
            for request_id in ("req-a", "req-b", "req-c")
        }

        async def embed_as(request_id: str):
            token = set_request_id(request_id)
            try:
                return await embedder.embed(texts_by_request[request_id])
            finally:
                reset_request_id(token)

        try:
            vectors = dict(
                zip(
                    texts_by_request,
                    await asyncio.gather(*(embed_as(req_id) for req_id in texts_by_request)),
                )
            )
            return vectors, texts_by_request
        finally:
            await embedder.aclose()
            await http_client.aclose()

    vectors, texts_by_request = anyio.run(exercise)

    assert peak == concurrency
    assert vectors == {
        request_id: _fake_embed(texts) for request_id, texts in texts_by_request.items()
    }
    assert sorted(calls) == sorted(
        (request_id, texts[start : start + 2])
        for request_id, texts in texts_by_request.items()
        for start in range(0, len(texts), 2)
    )


def test_all_batches_reuse_one_owned_http_client_and_aclose_closes_it(monkeypatch):
    created_clients = []
    closed = []
    real_async_client = httpx.AsyncClient

    class RecordingClient(real_async_client):
        def __init__(self, *args, **kwargs):
            kwargs.pop("limits", None)
            super().__init__(
                transport=httpx.MockTransport(
                    lambda req: _embedding_response(json.loads(req.content)["input"])
                )
            )
            created_clients.append(self)

        async def aclose(self):
            closed.append(self)
            await super().aclose()

    monkeypatch.setattr(httpx, "AsyncClient", RecordingClient)

    async def exercise():
        embedder = EmbeddingClient(
            endpoint="http://h:1",
            model="m",
            batch_size=1,
            timeout_s=30.0,
            concurrency=4,
        )
        await embedder.embed(["a", "b", "c"])
        await embedder.embed(["d", "e"])
        assert closed == []
        await embedder.aclose()

    anyio.run(exercise)

    assert len(created_clients) == 1
    assert closed == created_clients


def test_text_fails_at_its_deadline_while_a_batch_never_ends():
    async def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        if texts == ["stuck"]:
            await asyncio.Event().wait()
        return _embedding_response(texts)

    async def exercise():
        embedder, http_client = _client(handler, batch_size=1, timeout_s=5.0)
        try:
            with pytest.raises(TimeoutError):
                await embedder.embed(["quick", "stuck"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    _result, elapsed_s = run_in_virtual_time(exercise)
    assert elapsed_s == 5.0


def test_time_of_a_text_covers_all_its_batches_and_their_wait_for_a_place():
    sent = []

    async def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        sent.append(texts)
        await asyncio.sleep(2.0)
        return _embedding_response(texts)

    async def exercise():
        embedder, http_client = _client(handler, batch_size=1, concurrency=1, timeout_s=5.0)
        try:
            with pytest.raises(TimeoutError):
                await embedder.embed([str(index) for index in range(20)])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    _result, elapsed_s = run_in_virtual_time(exercise)
    assert elapsed_s == 5.0
    assert len(sent) == 3


def test_no_batch_of_a_text_is_sent_after_its_first_failed_one():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["input"])
        return httpx.Response(500)

    async def exercise():
        embedder, http_client = _client(handler, batch_size=1, concurrency=1)
        try:
            with pytest.raises(RuntimeError):
                await embedder.embed(["first", "second", "third"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)

    assert sent == [["first"]]


@pytest.mark.parametrize("status", (502, 503, 504))
def test_batch_that_the_provider_cannot_serve_for_a_moment_is_sent_once_more(status):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        calls.append(texts)
        if len(calls) == 1:
            return httpx.Response(status)
        return _embedding_response(texts)

    async def exercise():
        embedder, http_client = _client(handler)
        try:
            return await embedder.embed(["page"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    assert anyio.run(exercise) == _fake_embed(["page"])
    assert calls == [["page"], ["page"]]


def test_batch_whose_connection_breaks_is_sent_once_more():
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.RemoteProtocolError("server disconnected")
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        embedder, http_client = _client(handler)
        try:
            return await embedder.embed(["page"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    assert anyio.run(exercise) == _fake_embed(["page"])
    assert attempts == 2


def test_batch_that_fails_twice_fails_its_text():
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503)

    async def exercise():
        embedder, http_client = _client(handler)
        try:
            with pytest.raises(RuntimeError, match="503"):
                await embedder.embed(["page"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)
    assert attempts == 2


@pytest.mark.parametrize("status", (400, 401, 429, 500))
def test_batch_that_the_provider_refuses_is_not_sent_again(status):
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(status)

    async def exercise():
        embedder, http_client = _client(handler)
        try:
            with pytest.raises(RuntimeError, match=str(status)):
                await embedder.embed(["page"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)
    assert attempts == 1


def test_second_try_of_a_batch_does_not_outlast_the_time_of_its_text():
    attempts = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        await asyncio.Event().wait()

    async def exercise():
        embedder, http_client = _client(handler, timeout_s=3.0)
        try:
            with pytest.raises(TimeoutError):
                await embedder.embed(["page"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    _result, elapsed_s = run_in_virtual_time(exercise)
    assert attempts == 2
    assert elapsed_s == 3.0


def test_text_at_its_deadline_gives_its_places_back():
    async def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        if texts == ["stuck"]:
            await asyncio.Event().wait()
        return _embedding_response(texts)

    async def exercise():
        embedder, http_client = _client(handler, batch_size=1, concurrency=1, timeout_s=2.0)
        try:
            with pytest.raises(TimeoutError):
                await embedder.embed(["stuck"])
            return await embedder.embed(["next"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    result, _elapsed_s = run_in_virtual_time(exercise)
    assert result == _fake_embed(["next"])


@pytest.mark.parametrize(
    ("endpoint", "expected_url"),
    [
        ("https://embed.example/v1", "https://embed.example/v1/embeddings"),
        ("http://embed.example:8080/prefix", "http://embed.example:8080/prefix/v1/embeddings"),
        ("http://embed.example:8080", "http://embed.example:8080/v1/embeddings"),
        ("https://embed.example/custom/embeddings", "https://embed.example/custom/embeddings"),
    ],
)
def test_endpoint_url_preserves_scheme_path_and_default_port(endpoint, expected_url):
    seen_urls = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        embedder, http_client = _client(handler, endpoint=endpoint)
        try:
            await embedder.embed(["x"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)
    assert seen_urls == [expected_url]


def test_endpoint_parsing_requires_host():
    with pytest.raises(ValueError):
        EmbeddingClient(
            endpoint="https:///missing-host",
            model="m",
            batch_size=1,
            timeout_s=1.0,
            concurrency=1,
        )


def test_embedding_api_key_is_sent_as_bearer_header():
    seen_headers = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(request.headers)
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        embedder, http_client = _client(handler, api_key="secret")
        try:
            await embedder.embed(["x"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)
    assert seen_headers["authorization"] == "Bearer secret"
    assert "x-request-id" not in seen_headers


def test_embedding_request_id_is_forwarded():
    seen_headers = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(request.headers)
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        embedder, http_client = _client(handler)
        token = set_request_id("req-embed")
        try:
            await embedder.embed(["x"])
        finally:
            reset_request_id(token)
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)
    assert seen_headers["x-request-id"] == "req-embed"
    assert "authorization" not in seen_headers


def test_embedding_error_log_omits_upstream_body_and_redacts_credentials(caplog):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="secret upstream body")

    async def exercise():
        embedder, http_client = _client(handler, endpoint="http://user:pass@example.test:1")
        try:
            with pytest.raises(RuntimeError):
                await embedder.embed(["x"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    anyio.run(exercise)

    error_messages = [
        record.getMessage() for record in caplog.records if record.levelname == "ERROR"
    ]
    assert error_messages
    assert "secret upstream body" not in "\n".join(error_messages)
    assert "user:pass" not in "\n".join(error_messages)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"batch_size": 0}, "batch_size"),
        ({"concurrency": 0}, "concurrency"),
        ({"timeout_s": 0}, "timeout_s"),
        ({"timeout_s": float("nan")}, "timeout_s"),
        ({"timeout_s": float("inf")}, "timeout_s"),
        ({"timeout_s": True}, "timeout_s"),
    ],
)
def test_embedding_client_rejects_invalid_constructor_values(kwargs, match):
    values = {
        "endpoint": "http://h:1",
        "model": "m",
        "batch_size": 4,
        "timeout_s": 10.0,
        "concurrency": 2,
        **kwargs,
    }
    with pytest.raises(ValueError, match=match):
        EmbeddingClient(**values)


def test_embed_array_returns_compact_float32_matrix_preserving_order():
    import numpy as np

    def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        return _embedding_response(texts)

    async def exercise():
        embedder, http_client = _client(handler, batch_size=2, concurrency=2)
        try:
            return await embedder.embed_array(["alpha", "beta", "gamma", "delta", "epsilon"])
        finally:
            await embedder.aclose()
            await http_client.aclose()

    matrix = anyio.run(exercise)

    assert isinstance(matrix, np.ndarray)
    assert matrix.dtype == np.float32
    assert matrix.shape == (5, 16)
    expected = np.asarray(_fake_embed(["alpha", "beta", "gamma", "delta", "epsilon"]), dtype=np.float32)
    assert np.allclose(matrix, expected)
