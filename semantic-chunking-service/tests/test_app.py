import asyncio
from pathlib import Path

import chunking.app as appmod
from chunking.cluster_semantic import ClusterSemanticChunker
from chunking.embedding_function import EmbeddingFunction
import httpx
import pytest
from fastapi.testclient import TestClient

from tests.conftest import embedding_response, fake_embed

SMALL_SEGMENTS = {
    "initial_segment_tokens": 3,
    "min_chunk_tokens": 1,
    "max_chunk_tokens": 6,
}


class _FakeEmbedder:
    def __call__(self, texts):
        return fake_embed(texts)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(appmod, "_embedder", _FakeEmbedder())
    return TestClient(appmod.app)


def test_chunk_happy_path_passes_metadata_and_version(client):
    r = client.post("/chunk", json={
        "text": "Alpha beta gamma. " * 30,
        "source_type": "WEB_MARKDOWN",
        "metadata": {"source_url": "https://x.test", "title": "X"},
    })
    assert r.status_code == 200
    body = r.json()
    assert body["chunk_count"] == len(body["chunks"]) >= 1
    first = body["chunks"][0]
    assert first["metadata"]["source_url"] == "https://x.test"
    assert first["metadata"]["strategy_version"] == "cluster-semantic@1"
    assert first["metadata"]["chunk_strategy"]
    assert first["metadata"]["embedding_degraded"] is False
    assert body["chunk_strategy"]
    assert body["embedding_degraded"] is False
    assert first["position"] == 0


def test_embedding_failure_surfaces_fallback_marker(monkeypatch):
    class DownEmbedder:
        def __call__(self, texts):
            raise RuntimeError("embedding refused")

    monkeypatch.setattr(appmod, "_embedder", DownEmbedder())
    client = TestClient(appmod.app)

    r = client.post("/chunk", json={"text": "Alpha beta gamma. " * 80})

    assert r.status_code == 200
    body = r.json()
    assert body["chunk_strategy"] == "cluster-semantic-greedy-token"
    assert body["embedding_degraded"] is True
    assert body["chunks"][0]["metadata"]["chunk_strategy"] == "cluster-semantic-greedy-token"
    assert body["chunks"][0]["metadata"]["embedding_degraded"] is True


def test_unknown_strategy_version_is_400(client):
    r = client.post("/chunk", json={"text": "hi there friend", "strategy_version": "nope@9"})
    assert r.status_code == 400


def test_oversized_chunk_text_is_422(client):
    r = client.post("/chunk", json={"text": "x" * 200_001})
    assert r.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"max_chunk_tokens": 40, "initial_segment_tokens": 60},
        {"max_chunk_tokens": 40, "min_chunk_tokens": 60},
    ],
)
def test_invalid_chunk_param_relationships_are_400(client, params):
    r = client.post(
        "/chunk",
        json={
            "text": "Alpha beta gamma. " * 30,
            "params": params,
        },
    )

    assert r.status_code == 400


def test_web_markdown_preclean_strips_image_lines(client):
    r = client.post(
        "/chunk",
        json={
            "text": "Real prose here.\n\n![alt](http://img)\n\nMore prose.",
            "source_type": "WEB_MARKDOWN",
        },
    )
    assert "![alt]" not in r.json()["chunks"][0]["text"]


@pytest.mark.parametrize(
    "text",
    [
        "Alpha beta gamma.\n\nDelta epsilon.",
        "Español naïve e\u0301lan 東京.\n\nПривет мир.",
        "# Heading\r\n\r\nFirst paragraph.\r\n\r\nSecond paragraph.",
        "![diagram](https://example.test/image.png)\n\nEvidence below the image.",
        "Repeated paragraph.\n\nRepeated paragraph.\n\nDifferent ending.",
        "First paragraph.\n\nSecond paragraph.\n\nThird paragraph.",
    ],
)
def test_orchestrator_markdown_returns_exact_source_slices(client, text):
    response = client.post(
        "/chunk",
        json={
            "text": text,
            "source_type": "ORCHESTRATOR_MARKDOWN",
            "params": {"initial_segment_tokens": 3, "min_chunk_tokens": 1, "max_chunk_tokens": 6},
        },
    )

    assert response.status_code == 200
    chunks = response.json()["chunks"]
    assert chunks
    assert "".join(chunk["text"] for chunk in chunks) == text
    for chunk in chunks:
        assert chunk["verbatim"] is True
        assert chunk["text"] == text[chunk["start_index"]:chunk["end_index"]]


def test_orchestrator_markdown_fallback_preserves_exact_source_slices(monkeypatch):
    class DownEmbedder:
        def __call__(self, _texts):
            raise RuntimeError("embedding refused")

    monkeypatch.setattr(appmod, "_embedder", DownEmbedder())
    client = TestClient(appmod.app)
    text = "Alpha beta gamma. " * 80

    response = client.post(
        "/chunk",
        json={"text": text, "source_type": "ORCHESTRATOR_MARKDOWN"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["embedding_degraded"] is True
    for chunk in body["chunks"]:
        assert chunk["verbatim"] is True
        assert chunk["text"] == text[chunk["start_index"]:chunk["end_index"]]


def test_health_is_process_only(monkeypatch):
    class FailOnAccessEmbedder:
        def __getattribute__(self, name):
            raise AssertionError(f"health accessed embedder attribute {name}")

    monkeypatch.setattr(appmod, "_embedder", FailOnAccessEmbedder())

    response = TestClient(appmod.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_legacy_health_routes_are_not_exposed():
    client = TestClient(appmod.app)

    assert client.get("/livez").status_code == 404
    assert client.get("/healthz").status_code == 404


def test_docker_healthcheck_targets_health_only():
    dockerfile = (Path(__file__).parents[1] / "Dockerfile").read_text(encoding="utf-8")

    assert "http://localhost:8000/health" in dockerfile
    assert "/livez" not in dockerfile
    assert "/healthz" not in dockerfile


def test_request_id_header_is_echoed(client):
    response = client.get("/health", headers={"X-Request-ID": "chunk-req"})

    assert response.headers["X-Request-ID"] == "chunk-req"


def _text_of_segments(name, count):
    return "\n\n".join(f"{name}{index}a {name}{index}b {name}{index}c" for index in range(count))


def _spans(text):
    chunker = ClusterSemanticChunker(
        fake_embed, max_chunk_size=6, min_chunk_size=1, initial_segment_size=3
    )
    return [
        (chunk.start_index, chunk.end_index)
        for chunk in chunker.split_text_with_metadata(text, preserve_offsets=True)
    ]


def _chunk_at_once(texts_by_request):
    async def post_all():
        transport = httpx.ASGITransport(app=appmod.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://chunker") as client:
            return await asyncio.gather(
                *(
                    client.post(
                        "/chunk",
                        headers={"X-Request-ID": request_id},
                        json={
                            "text": text,
                            "source_type": "ORCHESTRATOR_MARKDOWN",
                            "params": SMALL_SEGMENTS,
                        },
                    )
                    for request_id, text in texts_by_request.items()
                )
            )

    responses = asyncio.run(post_all())
    assert [response.status_code for response in responses] == [200] * len(texts_by_request)
    return dict(zip(texts_by_request, (response.json() for response in responses)))


def test_simultaneous_requests_share_the_configured_embedding_limit(embedding_upstream):
    embedding_upstream.answer = embedding_upstream.answer_newest_first(4)
    texts = {name: _text_of_segments(name, 640) for name in ("alpha", "beta", "gamma")}

    bodies = _chunk_at_once(texts)

    assert embedding_upstream.peak_open_calls == 4
    assert len(embedding_upstream.calls) == 30
    for name, text in texts.items():
        own_calls = [
            call for call in embedding_upstream.calls if call.headers["X-Request-ID"] == name
        ]
        assert len(own_calls) == 10
        assert all(segment.startswith(name) for call in own_calls for segment in call.texts)
        assert bodies[name]["embedding_degraded"] is False
        assert [
            (chunk["start_index"], chunk["end_index"]) for chunk in bodies[name]["chunks"]
        ] == _spans(text)


def test_all_requests_use_one_http_client(embedding_upstream):
    _chunk_at_once({"alpha": _text_of_segments("alpha", 130)})
    _chunk_at_once({"beta": _text_of_segments("beta", 130)})

    first, *others = [call.transport for call in embedding_upstream.calls]
    assert len(others) == 5
    assert all(transport is first for transport in others)


def test_closing_the_service_closes_its_http_client(monkeypatch, embedding_upstream):
    closed = []

    async def aclose(transport):
        closed.append(transport)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "aclose", aclose)
    embedder = EmbeddingFunction(
        endpoint="http://h:1", model="m", batch_size=64, timeout_s=60, concurrency=4
    )
    monkeypatch.setattr(appmod, "_embedder", embedder)

    with TestClient(appmod.app) as client:
        client.post("/chunk", json={"text": _text_of_segments("alpha", 130)})
        assert closed == []

    assert embedding_upstream.calls[0].transport in closed


def _refused(_texts):
    return httpx.Response(500)


def _connection_lost(_texts):
    raise httpx.RemoteProtocolError("connection lost")


def _not_json(_texts):
    return httpx.Response(200, text="<html></html>")


def _without_vectors(_texts):
    return httpx.Response(200, json={"error": "overloaded"})


def _one_vector_short(texts):
    return embedding_response(texts[1:])


@pytest.mark.parametrize(
    "fail",
    [_refused, _connection_lost, _not_json, _without_vectors, _one_vector_short],
)
def test_failed_batch_degrades_only_its_text(embedding_upstream, fail):
    failed = []

    def answer(call):
        if "broken0a" in call.texts[0]:
            embedding_upstream.wait_until(
                lambda: any("healthy" in other.texts[0] for other in embedding_upstream.calls)
            )
            failed.append(call)
            return fail(call.texts)
        if "healthy" in call.texts[0]:
            embedding_upstream.wait_until(
                lambda: failed and failed[0] not in embedding_upstream.open_calls
            )
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    texts = {name: _text_of_segments(name, 130) for name in ("broken", "healthy")}

    bodies = _chunk_at_once(texts)

    assert bodies["broken"]["embedding_degraded"] is True
    assert bodies["broken"]["chunk_strategy"] == "cluster-semantic-greedy-token"
    assert "".join(chunk["text"] for chunk in bodies["broken"]["chunks"]) == texts["broken"]
    assert bodies["healthy"]["embedding_degraded"] is False
    assert [
        (chunk["start_index"], chunk["end_index"]) for chunk in bodies["healthy"]["chunks"]
    ] == _spans(texts["healthy"])


def test_text_that_outlasts_its_time_degrades_alone(monkeypatch, embedding_upstream):
    def answer(call):
        if "slow1a" in call.texts[0]:
            return embedding_upstream.never_answer(call)
        if "healthy" in call.texts[0]:
            embedding_upstream.wait_until(
                lambda: any("slow1a" in other.texts[0] for other in embedding_upstream.calls)
            )
        return embedding_response(call.texts)

    embedding_upstream.answer = answer
    monkeypatch.setattr(
        appmod,
        "_embedder",
        EmbeddingFunction(
            endpoint="http://h:1",
            model="m",
            batch_size=1,
            timeout_s=0.25,
            concurrency=4,
        ),
    )

    bodies = _chunk_at_once({name: _text_of_segments(name, 3) for name in ("slow", "healthy")})
    later = _chunk_at_once({"later": _text_of_segments("later", 3)})

    assert bodies["slow"]["embedding_degraded"] is True
    assert bodies["slow"]["chunks"]
    assert bodies["healthy"]["embedding_degraded"] is False
    assert later["later"]["embedding_degraded"] is False
