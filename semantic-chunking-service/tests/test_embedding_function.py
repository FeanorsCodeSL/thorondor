from concurrent.futures import ThreadPoolExecutor
import threading

import httpx
import pytest

import chunking.embedding_function as ef
from chunking.observability import reset_request_id, set_request_id
from tests.conftest import embedding_response, fake_embed


def _embedding_function(**overrides) -> ef.EmbeddingFunction:
    values = {
        "endpoint": "http://h:1",
        "model": "m",
        "batch_size": 64,
        "timeout_s": 60,
        "concurrency": 4,
    }
    return ef.EmbeddingFunction(**{**values, **overrides})


def test_batches_and_preserves_order(embedding_upstream):
    texts = ["a", "bb", "ccc", "dddd", "e"]

    out = _embedding_function(batch_size=2)(texts)

    assert out == fake_embed(texts)
    assert sorted(call.texts for call in embedding_upstream.calls) == [
        ["a", "bb"],
        ["ccc", "dddd"],
        ["e"],
    ]
    assert {call.url for call in embedding_upstream.calls} == {"http://h:1/v1/embeddings"}
    assert {call.model for call in embedding_upstream.calls} == {"m"}


@pytest.mark.parametrize("concurrency", [1, 4])
def test_simultaneous_texts_share_the_limit_and_keep_their_order_and_request_id(
    embedding_upstream, concurrency
):
    embedding_upstream.answer = embedding_upstream.answer_newest_first(concurrency)
    embed = _embedding_function(batch_size=2, concurrency=concurrency)
    texts_by_request = {
        request_id: [f"{request_id} segment {index}" for index in range(20)]
        for request_id in ("req-a", "req-b", "req-c")
    }

    def embed_as(request_id):
        token = set_request_id(request_id)
        try:
            return embed(texts_by_request[request_id])
        finally:
            reset_request_id(token)

    with ThreadPoolExecutor(len(texts_by_request)) as callers:
        vectors = dict(zip(texts_by_request, callers.map(embed_as, texts_by_request)))

    assert embedding_upstream.peak_open_calls == concurrency
    assert vectors == {
        request_id: fake_embed(texts) for request_id, texts in texts_by_request.items()
    }
    assert sorted(
        (call.headers["X-Request-ID"], call.texts) for call in embedding_upstream.calls
    ) == sorted(
        (request_id, texts[start : start + 2])
        for request_id, texts in texts_by_request.items()
        for start in range(0, len(texts), 2)
    )


def test_all_batches_use_one_http_client(embedding_upstream):
    embed = _embedding_function(batch_size=1)

    embed(["a", "b", "c"])
    embed(["d", "e"])

    first, *others = [call.transport for call in embedding_upstream.calls]
    assert len(others) == 4
    assert all(transport is first for transport in others)


def test_text_fails_at_its_deadline_while_a_batch_never_ends(embedding_upstream):
    def answer(call):
        if call.texts == ["stuck"]:
            return embedding_upstream.never_answer(call)
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    embed = _embedding_function(batch_size=1, timeout_s=0.05)

    with pytest.raises(Exception):
        embed(["quick", "stuck"])


def test_time_of_a_text_covers_all_its_batches_and_their_wait_for_a_place(embedding_upstream):
    text_failed = threading.Event()

    def answer(call):
        text_failed.wait(0.02)
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    embed = _embedding_function(batch_size=1, concurrency=1, timeout_s=0.05)
    texts = [str(index) for index in range(100)]

    with pytest.raises(Exception):
        embed(texts)

    text_failed.set()
    embedding_upstream.settle()
    assert len(embedding_upstream.calls) < len(texts) / 2


def test_failed_text_stops_sending_its_batches(embedding_upstream):
    text_failed = threading.Event()

    def answer(call):
        if call.texts == ["0"]:
            return httpx.Response(500)
        text_failed.wait(1)
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    embed = _embedding_function(batch_size=1, concurrency=1)

    with pytest.raises(RuntimeError):
        embed([str(index) for index in range(10)])

    text_failed.set()
    embedding_upstream.settle()
    assert len(embedding_upstream.calls) <= 2


def test_no_batch_of_a_text_is_sent_after_its_first_failed_one(embedding_upstream):
    embedding_upstream.answer = lambda _call: httpx.Response(500)

    with pytest.raises(RuntimeError):
        _embedding_function(batch_size=1, concurrency=1)(["first", "second", "third"])

    embedding_upstream.settle()
    assert [call.texts for call in embedding_upstream.calls] == [["first"]]


@pytest.mark.parametrize("status", (502, 503, 504))
def test_batch_that_the_provider_cannot_serve_for_a_moment_is_sent_once_more(
    embedding_upstream, status
):
    def answer(call):
        if len(embedding_upstream.calls) == 1:
            return httpx.Response(status)
        return embedding_response(call.texts)

    embedding_upstream.answer = answer

    assert _embedding_function()(["page"]) == fake_embed(["page"])
    assert [call.texts for call in embedding_upstream.calls] == [["page"], ["page"]]


def test_batch_whose_connection_breaks_is_sent_once_more(embedding_upstream):
    def answer(call):
        if len(embedding_upstream.calls) == 1:
            raise httpx.RemoteProtocolError("server disconnected")
        return embedding_response(call.texts)

    embedding_upstream.answer = answer

    assert _embedding_function()(["page"]) == fake_embed(["page"])


def test_batch_that_fails_twice_fails_its_text(embedding_upstream):
    embedding_upstream.answer = lambda _call: httpx.Response(503)

    with pytest.raises(RuntimeError, match="503"):
        _embedding_function()(["page"])

    assert len(embedding_upstream.calls) == 2


@pytest.mark.parametrize("status", (400, 401, 429, 500))
def test_batch_that_the_provider_refuses_is_not_sent_again(embedding_upstream, status):
    embedding_upstream.answer = lambda _call: httpx.Response(status)

    with pytest.raises(RuntimeError, match=str(status)):
        _embedding_function()(["page"])

    assert len(embedding_upstream.calls) == 1


def test_second_try_of_a_batch_does_not_outlast_the_time_of_its_text(embedding_upstream):
    def answer(call):
        if len(embedding_upstream.calls) == 1:
            return httpx.Response(503)
        return embedding_upstream.never_answer(call)

    embedding_upstream.answer = answer

    with pytest.raises(TimeoutError):
        _embedding_function(timeout_s=0.25)(["page"])


def test_text_at_its_deadline_gives_its_places_back(embedding_upstream):
    def answer(call):
        if call.texts == ["stuck"]:
            return embedding_upstream.never_answer(call)
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    embed = _embedding_function(batch_size=1, concurrency=1, timeout_s=0.25)

    with pytest.raises(TimeoutError):
        embed(["stuck"])

    assert embed(["next"]) == fake_embed(["next"])


def test_non_200_raises(embedding_upstream):
    embedding_upstream.answer = lambda _call: httpx.Response(500, text="boom")

    with pytest.raises(RuntimeError):
        _embedding_function()(["x"])


@pytest.mark.parametrize(
    ("endpoint", "expected_url"),
    [
        ("https://embed.example/v1", "https://embed.example/v1/embeddings"),
        ("http://embed.example:8080/prefix", "http://embed.example:8080/prefix/v1/embeddings"),
        ("http://embed.example:8080", "http://embed.example:8080/v1/embeddings"),
        ("https://embed.example/custom/embeddings", "https://embed.example/custom/embeddings"),
    ],
)
def test_endpoint_url_preserves_scheme_path_and_default_port(
    embedding_upstream, endpoint, expected_url
):
    _embedding_function(endpoint=endpoint)(["x"])

    assert [call.url for call in embedding_upstream.calls] == [expected_url]


def test_endpoint_parsing_requires_host():
    with pytest.raises(ValueError):
        _embedding_function(endpoint="https:///missing-host")


def test_embedding_api_key_is_sent_as_bearer_header(embedding_upstream):
    _embedding_function(api_key="secret")(["x"])

    headers = embedding_upstream.calls[0].headers
    assert headers["Authorization"] == "Bearer secret"
    assert "X-Request-ID" not in headers


def test_embedding_request_id_is_forwarded(embedding_upstream):
    token = set_request_id("req-embed")
    try:
        _embedding_function()(["x"])
    finally:
        reset_request_id(token)

    headers = embedding_upstream.calls[0].headers
    assert headers["X-Request-ID"] == "req-embed"
    assert "Authorization" not in headers


def test_embedding_error_log_omits_upstream_body(embedding_upstream, caplog):
    embedding_upstream.answer = lambda _call: httpx.Response(500, text="secret upstream body")

    with pytest.raises(RuntimeError):
        _embedding_function(endpoint="http://user:pass@example.test:1")(["x"])

    error_messages = [record.getMessage() for record in caplog.records if record.levelname == "ERROR"]
    assert error_messages
    assert "secret upstream body" not in "\n".join(error_messages)
    assert "user:pass" not in "\n".join(error_messages)
