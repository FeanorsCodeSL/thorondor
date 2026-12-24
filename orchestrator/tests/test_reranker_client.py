import asyncio
import json
import logging

import anyio
import httpx
import pytest

from orchestrator.clients.reranker_client import RerankerClient, RerankerUnavailable
from orchestrator.observability import JsonFormatter, reset_request_id, set_request_id
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import Chunk


def _chunks():
    return [
        Chunk("a", 1, "u1", "T1", 0),
        Chunk("b", 1, "u2", "T2", 0),
        Chunk("c", 1, "u3", "T3", 0),
    ]


def _reranker(**kwargs) -> RerankerClient:
    values = {
        "endpoint": "http://reranker:80",
        "model": "m",
        "path": "/rerank",
        "batch_size": 32,
        "timeout_s": 30.0,
        "stage_timeout_s": 45.0,
    }
    values.update(kwargs)
    return RerankerClient(**values)


def test_maps_scores_by_index(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"results": [{"index": 1, "score": 0.9}, {"index": 0, "score": 0.2}]})
    )
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(_reranker().rerank, "q", _chunks())

    assert out[0].chunk.text == "b"
    assert out[0].score == 0.9
    assert [item.chunk.text for item in out] == ["b", "a", "c"]
    assert out[2].score < 0.2


def test_indexless_response_maps_positionally(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"results": [{"score": 0.9}, {"score": 0.4}, {"score": 0.1}]})
    )
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(_reranker().rerank, "q", _chunks())

    assert [(item.chunk.text, item.score) for item in out] == [("a", 0.9), ("b", 0.4), ("c", 0.1)]


def test_partial_response_floor_scores_missing_chunks(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"results": [{"index": 2, "score": 0.5}]}))
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(_reranker().rerank, "q", _chunks())

    assert [item.chunk.text for item in out] == ["c", "a", "b"]
    assert len(out) == 3
    assert out[1].score == out[2].score
    assert out[1].score < out[0].score


def test_empty_results_raise_unavailable(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"results": []}))
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    with pytest.raises(RerankerUnavailable):
        anyio.run(_reranker().rerank, "q", _chunks())


def test_malformed_result_raises_unavailable(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"results": [{"index": 0, "score": "bad"}]}))
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    with pytest.raises(RerankerUnavailable):
        anyio.run(_reranker().rerank, "q", _chunks())


def test_non_200_raises(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(500, json={}))
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    with pytest.raises(RerankerUnavailable):
        anyio.run(_reranker().rerank, "q", _chunks())


def test_custom_path_and_relevance_score_shape(monkeypatch):
    seen = {}

    def handler(req):
        seen["path"] = req.url.path
        return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.7}]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(_reranker(endpoint="http://reranker:8080", path="/reranking").rerank, "q", _chunks())

    assert seen["path"] == "/reranking"
    assert out[0].score == 0.7
    assert len(out) == 3


def test_api_key_is_sent_as_bearer_header(monkeypatch):
    seen = {}

    def handler(req):
        seen["authorization"] = req.headers.get("authorization")
        return httpx.Response(200, json={"results": [{"index": 0, "score": 0.7}]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    anyio.run(_reranker(api_key="secret").rerank, "q", _chunks())

    assert seen["authorization"] == "Bearer secret"


def test_request_id_is_forwarded(monkeypatch):
    seen = {}

    def handler(req):
        seen["request_id"] = req.headers.get("x-request-id")
        return httpx.Response(200, json={"results": [{"index": 0, "score": 0.7}]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    token = set_request_id("req-789")
    try:
        anyio.run(_reranker().rerank, "q", _chunks())
    finally:
        reset_request_id(token)

    assert seen["request_id"] == "req-789"


def test_batches_requests_and_maps_local_indexes_to_global_chunks():
    seen_document_batches = []

    def handler(req):
        import json

        documents = json.loads(req.content)["documents"]
        seen_document_batches.append(documents)
        return httpx.Response(200, json={"results": [{"index": len(documents) - 1, "score": 0.9}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    reranker = _reranker(client=client, batch_size=2)

    out = anyio.run(reranker.rerank, "q", _chunks())

    assert seen_document_batches == [["a", "b"], ["c"]]
    assert [item.chunk.text for item in out[:2]] == ["b", "c"]
    assert out.telemetry.batches == 2
    assert out.telemetry.batches_failed == 0
    assert out.telemetry.floor_filled is True
    assert out.telemetry.scored_count == 2
    assert not hasattr(reranker, "last_batches")


def test_partial_batch_failure_keeps_successful_scores_and_floor_fills_failed_batch():
    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        if calls == 2:
            return httpx.Response(500, json={})
        return httpx.Response(200, json={"results": [{"index": 0, "score": 0.9}, {"index": 1, "score": 0.8}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    reranker = _reranker(client=client, batch_size=2)
    chunks = _chunks() + [Chunk("d", 1, "u4", "T4", 0)]

    out = anyio.run(reranker.rerank, "q", chunks)

    assert len(out) == 4
    assert out.telemetry.batches == 2
    assert out.telemetry.batches_failed == 1
    assert out.telemetry.floor_filled is True
    assert out.telemetry.scored_count == 2
    assert [item.chunk.text for item in out[:2]] == ["a", "b"]
    assert out[2].score == out[3].score
    assert out[2].score < out[1].score


def test_all_batch_failures_raise_unavailable():
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(500, json={})))
    reranker = _reranker(client=client, batch_size=2)

    with pytest.raises(RerankerUnavailable) as exc:
        anyio.run(reranker.rerank, "q", _chunks())

    assert exc.value.telemetry.batches == 2
    assert exc.value.telemetry.batches_failed == 2


def test_concurrent_calls_keep_request_owned_telemetry_isolated():
    first_started = anyio.Event()
    release_first = anyio.Event()

    async def handler(req):
        import json

        payload = json.loads(req.content)
        if payload["query"] == "first" and payload["documents"][0] == "a":
            first_started.set()
            await release_first.wait()
        if payload["query"] == "second":
            release_first.set()
            return httpx.Response(500, json={})
        return httpx.Response(200, json={"results": [{"index": 0, "score": 0.9}]})

    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=1,
    )
    outcomes = {}

    async def run(name, chunks):
        try:
            outcomes[name] = await reranker.rerank(name, chunks)
        except RerankerUnavailable as exc:
            outcomes[name] = exc

    async def exercise():
        async with anyio.create_task_group() as group:
            group.start_soon(run, "first", _chunks()[:2])
            await first_started.wait()
            group.start_soon(run, "second", _chunks()[:1])

    anyio.run(exercise)

    assert outcomes["first"].telemetry.batches == 2
    assert outcomes["first"].telemetry.batches_failed == 0
    assert outcomes["second"].telemetry.batches == 1
    assert outcomes["second"].telemetry.batches_failed == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("timeout_s", 0.0),
        ("timeout_s", -1.0),
        ("timeout_s", float("nan")),
        ("timeout_s", float("inf")),
        ("timeout_s", True),
        ("stage_timeout_s", 0.0),
        ("stage_timeout_s", -5.0),
        ("stage_timeout_s", float("nan")),
        ("stage_timeout_s", float("inf")),
        ("stage_timeout_s", float("-inf")),
        ("stage_timeout_s", True),
    ],
)
def test_constructor_rejects_non_positive_non_finite_or_boolean_timeouts(field, value):
    with pytest.raises(ValueError, match=field):
        _reranker(**{field: value})


def test_accepts_rank_score_zero_and_negative_scores():
    transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            json={
                "results": [
                    {"index": 0, "rank_score": 0.0},
                    {"index": 1, "score": -2.5},
                    {"index": 2, "relevance_score": 1},
                ]
            },
        )
    )
    reranker = _reranker(client=httpx.AsyncClient(transport=transport))

    out = anyio.run(reranker.rerank, "q", _chunks())

    assert [(item.chunk.text, item.score) for item in out] == [
        ("a", 0.0),
        ("b", -2.5),
        ("c", 1.0),
    ]
    assert out.telemetry.floor_filled is False


@pytest.mark.parametrize(
    "raw_body",
    [
        b'{"results":[{"index":0}]}',
        b'{"results":[{"index":0,"score":null}]}',
        b'{"results":[{"index":0,"score":null,"relevance_score":0.8}]}',
        b'{"results":[{"index":0,"score":true}]}',
        b'{"results":[{"index":0,"score":false}]}',
        b'{"results":[{"index":0,"score":"0.5"}]}',
        b'{"results":[{"index":0,"score":"bad"}]}',
        b'{"results":[{"index":0,"score":NaN}]}',
        b'{"results":[{"index":0,"score":Infinity}]}',
        b'{"results":[{"index":0,"score":-Infinity}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":99}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":99,"score":null}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":-1,"score":true}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":99,"score":NaN}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":0}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":0,"score":null}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":0,"score":false}]}',
        b'{"results":[{"index":0,"score":0.9},{"index":0,"score":Infinity}]}',
    ],
)
def test_invalid_score_on_any_item_rejects_entire_batch_and_logs_warning(
    caplog,
    raw_body,
):
    secret_query = "private query must never appear in reranker logs"
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            content=raw_body,
            headers={"content-type": "application/json"},
        )
    )
    reranker = _reranker(client=httpx.AsyncClient(transport=transport))

    with pytest.raises(RerankerUnavailable) as exc:
        anyio.run(reranker.rerank, secret_query, _chunks())

    assert exc.value.telemetry.batches == 1
    assert exc.value.telemetry.batches_failed == 1
    warning_records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]
    assert len(warning_records) == 1
    formatted = json.loads(JsonFormatter().format(warning_records[0]))
    assert formatted["event"] == "reranker_batch_failed"
    assert formatted["batch_index"] == 0
    assert formatted["reason"] in {"invalid_score", "missing_score"}
    assert secret_query not in json.dumps(formatted)


def test_valid_out_of_range_and_duplicate_indexes_are_still_ignored():
    transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            json={
                "results": [
                    {"index": 99, "score": 0.9},
                    {"index": 0, "score": 0.8},
                    {"index": 0, "score": 0.2},
                ]
            },
        )
    )
    reranker = _reranker(client=httpx.AsyncClient(transport=transport))

    out = anyio.run(reranker.rerank, "q", _chunks())

    assert out[0].chunk.text == "a"
    assert out[0].score == 0.8
    assert out.telemetry.scored_count == 1
    assert out.telemetry.floor_filled is True


def test_stage_deadline_preserves_completed_batch_and_skips_unlaunched_batches(caplog):
    secret_query = "confidential query text for batch timeout"
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    calls = 0

    async def handler(_req):
        nonlocal calls
        calls += 1
        if calls == 1:
            await asyncio.sleep(10)
            return httpx.Response(
                200,
                json={"results": [{"index": 0, "score": 2.0}, {"index": 1, "score": 1.5}]},
            )
        await asyncio.Event().wait()

    chunks = [Chunk(f"c{i}", 1, f"u{i}", f"T{i}", i) for i in range(6)]
    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=2,
        timeout_s=30.0,
        stage_timeout_s=15.0,
    )

    out, ended_at = run_in_virtual_time(reranker.rerank, secret_query, chunks)

    assert ended_at == 15.0
    assert calls == 2
    assert out.telemetry.batches == 2
    assert out.telemetry.batches_failed == 1
    assert out.telemetry.floor_filled is True
    assert out.telemetry.scored_count == 2
    assert [(item.chunk.text, item.score) for item in out[:2]] == [
        ("c0", 2.0),
        ("c1", 1.5),
    ]
    assert all(item.score == 0.5 for item in out[2:])
    assert all(item.score_components[0].name == "reranker_floor" for item in out[2:])
    records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]
    assert len(records) == 1
    formatted = json.loads(JsonFormatter().format(records[0]))
    assert formatted["event"] == "reranker_batch_failed"
    assert formatted["batch_index"] == 1
    assert formatted["reason"] == "timeout"
    assert secret_query not in json.dumps(formatted)


def test_per_batch_timeout_leaves_remaining_stage_budget_for_next_batch(caplog):
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    calls = 0

    async def handler(_req):
        nonlocal calls
        calls += 1
        if calls == 1:
            await asyncio.Event().wait()
        await asyncio.sleep(2)
        return httpx.Response(
            200,
            json={"results": [{"index": 0, "score": 0.9}, {"index": 1, "score": 0.7}]},
        )

    chunks = [Chunk(f"c{i}", 1, f"u{i}", f"T{i}", i) for i in range(4)]
    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=2,
        timeout_s=10.0,
        stage_timeout_s=25.0,
    )

    out, ended_at = run_in_virtual_time(reranker.rerank, "q", chunks)

    assert ended_at == 12.0
    assert calls == 2
    assert out.telemetry.batches == 2
    assert out.telemetry.batches_failed == 1
    assert out.telemetry.floor_filled is True
    assert out.telemetry.scored_count == 2
    assert [(item.chunk.text, item.score) for item in out[:2]] == [
        ("c2", 0.9),
        ("c3", 0.7),
    ]
    assert all(item.score < 0.7 for item in out[2:])


def test_first_batch_stage_timeout_raises_unavailable_with_exact_telemetry(caplog):
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    calls = 0

    async def handler(_req):
        nonlocal calls
        calls += 1
        await asyncio.Event().wait()

    chunks = [Chunk(f"c{i}", 1, f"u{i}", f"T{i}", i) for i in range(4)]
    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=2,
        timeout_s=10.0,
        stage_timeout_s=10.0,
    )

    async def run():
        with pytest.raises(RerankerUnavailable) as exc:
            await reranker.rerank("q", chunks)
        return exc.value

    exc_value, ended_at = run_in_virtual_time(run)

    assert ended_at == 10.0
    assert calls == 1
    assert exc_value.telemetry.batches == 1
    assert exc_value.telemetry.batches_failed == 1
    assert exc_value.telemetry.floor_filled is False
    assert exc_value.telemetry.scored_count == 0
    records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]
    assert len(records) == 1
    formatted = json.loads(JsonFormatter().format(records[0]))
    assert formatted["batch_index"] == 0
    assert formatted["reason"] == "timeout"


def test_external_cancellation_propagates_immediately_without_logging_failure(caplog):
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def handler(_req):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=1,
        timeout_s=30.0,
        stage_timeout_s=45.0,
    )

    async def exercise():
        task = asyncio.create_task(reranker.rerank("q", _chunks()))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    _result, ended_at = run_in_virtual_time(exercise)

    assert ended_at == 0.0
    assert cancelled.is_set()
    assert not [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]


def test_invalid_score_in_second_batch_preserves_first_batch_and_logs_batch_index(caplog):
    secret_query = "never log this query on invalid batch"
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")
    calls = 0

    def handler(_req):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={"results": [{"index": 0, "score": 0.9}, {"index": 1, "score": 0.6}]},
            )
        return httpx.Response(
            200,
            content=b'{"results":[{"index":0,"score":0.8},{"index":99,"score":NaN}]}',
            headers={"content-type": "application/json"},
        )

    chunks = [Chunk(f"c{i}", 1, f"u{i}", f"T{i}", i) for i in range(4)]
    reranker = _reranker(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        batch_size=2,
    )

    out = anyio.run(reranker.rerank, secret_query, chunks)

    assert out.telemetry.batches == 2
    assert out.telemetry.batches_failed == 1
    assert out.telemetry.floor_filled is True
    assert out.telemetry.scored_count == 2
    assert [(item.chunk.text, item.score) for item in out[:2]] == [
        ("c0", 0.9),
        ("c1", 0.6),
    ]
    assert all(item.score < 0.6 for item in out[2:])
    records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]
    assert len(records) == 1
    formatted = json.loads(JsonFormatter().format(records[0]))
    assert formatted["batch_index"] == 1
    assert formatted["reason"] == "invalid_score"
    assert secret_query not in json.dumps(formatted)


@pytest.mark.parametrize(
    ("outcome", "expected_reason"),
    [
        (httpx.ConnectError("connect failed"), "transport_error"),
        (httpx.ReadTimeout("read timed out"), "timeout"),
        (httpx.Response(503, json={}), "status_503"),
        (httpx.Response(200, content=b"not json"), "invalid_json"),
        (httpx.Response(200, json=[1, 2, 3]), "malformed_response"),
        (httpx.Response(200, json={"results": [{"index": True, "score": 0.5}]}), "invalid_index"),
    ],
)
def test_batch_failure_reasons_are_logged_without_raw_query(
    caplog,
    outcome,
    expected_reason,
):
    secret_query = "sensitive query string"
    caplog.set_level(logging.WARNING, logger="orchestrator.clients.reranker_client")

    def handler(_req):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    reranker = _reranker(client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    with pytest.raises(RerankerUnavailable):
        anyio.run(reranker.rerank, secret_query, _chunks())

    records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "reranker_batch_failed"
    ]
    assert len(records) == 1
    formatted = json.loads(JsonFormatter().format(records[0]))
    assert formatted["event"] == "reranker_batch_failed"
    assert formatted["batch_index"] == 0
    assert formatted["reason"] == expected_reason
    assert secret_query not in json.dumps(formatted)
