import json

import anyio
import httpx

from orchestrator.chunking.cluster_semantic import ClusterSemanticChunker
from orchestrator.chunking.embedding_client import EmbeddingClient
from orchestrator.chunking.service import InProcessSemanticChunker
from orchestrator.clients.crawl4ai_client import Crawl4aiExtractor
from orchestrator.clients.reranker_client import RerankerClient
from orchestrator.clients.searxng_client import SearxngDiscovery
from orchestrator.types import Chunk, Page


def test_stage_clients_reuse_one_async_client_per_instance(monkeypatch):
    created = 0
    embedding_requests = 0

    def handler(req):
        nonlocal embedding_requests
        path = req.url.path
        if path == "/config":
            return httpx.Response(200, json={"engines": [{"name": "bing"}]})
        if path == "/search":
            return httpx.Response(
                200,
                json={"results": [{"url": "https://a.test", "engine": "bing", "score": 1.0}]},
            )
        if path == "/crawl":
            url = json.loads(req.content)["urls"][0]
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "results": [{"success": True, "url": url, "markdown": {"raw_markdown": "content"}}],
                },
            )
        if path == "/v1/embeddings":
            embedding_requests += 1
            inputs = json.loads(req.content)["input"]
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": idx, "embedding": [1.0, 0.0]}
                        for idx, _ in enumerate(inputs)
                    ]
                },
            )
        if path == "/rerank":
            return httpx.Response(200, json={"results": [{"index": 0, "score": 1.0}]})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def client_factory(*args, **kwargs):
        nonlocal created
        created += 1
        return real_async_client(transport=transport)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)

    async def exercise():
        discovery = SearxngDiscovery("http://searxng:8080", config_cache_ttl_s=5.0)
        extractor = Crawl4aiExtractor(
            "http://crawl4ai:11235",
            2,
            25,
            respect_robots_txt=True,
            per_host_concurrency=1,
            crawler_user_agent="ThorondorBot/1.0 (+https://example.test/contact)",
            url_safety=lambda _url: True,
        )
        embedder = EmbeddingClient(
            endpoint="http://embedding:80",
            model="bge-m3",
            batch_size=64,
            timeout_s=30.0,
            concurrency=4,
        )
        chunker = InProcessSemanticChunker(
            chunker=ClusterSemanticChunker(
                embedder=embedder,
                max_chunk_size=10,
                min_chunk_size=2,
                initial_segment_size=3,
            ),
            concurrency=4,
            timeout_s=45.0,
            embedder=embedder,
        )
        reranker = RerankerClient(
            "http://reranker:80",
            "m",
            path="/rerank",
            batch_size=32,
            timeout_s=30.0,
            stage_timeout_s=45.0,
        )
        multi_segment_text = "alpha beta gamma.\n\ndelta epsilon zeta."

        for _ in range(2):
            await discovery.search("q", ["bing"])
            await extractor.extract(["https://a.test"])
            await chunker.chunk([Page("https://a.test", "T", multi_segment_text)])
            await reranker.rerank("q", [Chunk("chunk", 1, "https://a.test", "T", 0)])

        for client in (discovery, extractor, chunker, reranker):
            await client.aclose()

    anyio.run(exercise)

    assert created == 4
    assert embedding_requests == 2
