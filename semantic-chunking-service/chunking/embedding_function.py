"""
Embedding Function for ClusterSemanticChunker.

This module provides an embedding function compatible with ClusterSemanticChunker
that uses the OpenAI-compatible embedding API (/v1/embeddings) to generate embeddings.
Works with any server that speaks /v1/embeddings (vLLM, text-embeddings-inference,
Infinity, Ollama, ...).
"""
import asyncio
import builtins
import logging
import threading
import time
from typing import Optional
from urllib.parse import urlparse, urlunparse

import httpx

from .observability import redact_url, request_id_headers

logger = logging.getLogger(__name__)

TEMPORARY_FAILURE_STATUSES = frozenset({502, 503, 504})


def _normalize_embedding_endpoint(endpoint: str) -> str:
    """Normalize an embedding endpoint while preserving scheme, host, and path."""
    raw = endpoint.strip().rstrip("/")
    parsed = urlparse(raw if "://" in raw else f"http://{raw}")
    if not parsed.hostname:
        raise ValueError(f"EMBEDDING_ENDPOINT URL is missing hostname: {endpoint}")
    return urlunparse((
        parsed.scheme or "http",
        parsed.netloc,
        parsed.path.rstrip("/"),
        "",
        "",
        "",
    )).rstrip("/")


def _embedding_api_url(base_url: str) -> str:
    """Return the OpenAI-compatible embeddings URL for a normalized base URL."""
    base = base_url.rstrip("/")
    path = urlparse(base).path.rstrip("/")
    if path.endswith("/embeddings"):
        return base
    if path.endswith("/v1"):
        return f"{base}/embeddings"
    return f"{base}/v1/embeddings"


class EmbeddingFunction:
    """
    Embedding function using an OpenAI-compatible embedding API.

    Provides a callable interface compatible with ClusterSemanticChunker's
    embedding_function parameter, calling the /v1/embeddings endpoint.

    Usage:
        embed_fn = EmbeddingFunction(
            endpoint=settings.embedding_endpoint,
            model=settings.embedding_model,
            batch_size=settings.embedding_batch_size,
            timeout_s=settings.embedding_timeout_s,
            concurrency=settings.embedding_concurrency,
            api_key=settings.embedding_api_key,
        )
        embeddings = embed_fn(["text 1", "text 2", "text 3"])
    """

    def __init__(
        self,
        endpoint: str,
        model: str,
        batch_size: int,
        timeout_s: float,
        concurrency: int,
        api_key: Optional[str] = None,
    ) -> None:
        self._model = model
        self._batch_size = batch_size
        self._timeout_s = timeout_s
        self._api_key = api_key
        self._base_url = _normalize_embedding_endpoint(endpoint)
        parsed = urlparse(self._base_url)
        self._host = parsed.hostname or self._base_url
        self._embeddings_url = _embedding_api_url(self._base_url)
        self._places = asyncio.Semaphore(concurrency)
        self._client = httpx.AsyncClient(
            timeout=None,
            limits=httpx.Limits(
                max_connections=concurrency,
                max_keepalive_connections=concurrency,
            ),
        )
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever,
            name="embedding",
            daemon=True,
        )
        self._thread.start()

        logger.info(
            f"[Embedding] Initialized: model={self._model}, "
            f"endpoint={redact_url(self._embeddings_url)}, batch_size={self._batch_size}, "
            f"concurrency={concurrency}"
        )

    @property
    def model(self) -> str:
        return self._model

    @property
    def host(self) -> str:
        return self._host

    def close(self) -> None:
        asyncio.run_coroutine_threadsafe(self._client.aclose(), self._loop).result()
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join()
        self._loop.close()

    def __call__(self, input: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        if not input:
            return []

        batches = [
            input[start : start + self._batch_size]
            for start in range(0, len(input), self._batch_size)
        ]
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else None
        headers = request_id_headers(headers)
        logger.info(
            f"[Embedding] Processing {len(input)} texts in {len(batches)} batches (batch_size={self._batch_size})"
        )

        start_time = time.perf_counter()
        try:
            all_embeddings = asyncio.run_coroutine_threadsafe(
                self._embed_batches(batches, headers), self._loop
            ).result()

            elapsed = time.perf_counter() - start_time

            if len(all_embeddings) != len(input):
                logger.warning(
                    f"[Embedding] Count mismatch after {elapsed:.2f}s: "
                    f"got {len(all_embeddings)}, expected {len(input)}"
                )

            embed_dim = len(all_embeddings[0]) if all_embeddings and all_embeddings[0] else 0
            throughput = len(input) / elapsed if elapsed > 0 else 0
            logger.info(
                f"[Embedding] Success: {len(all_embeddings)} embeddings "
                f"({embed_dim} dims) in {elapsed:.2f}s ({throughput:.1f} texts/sec)"
            )
            return all_embeddings

        except Exception as e:
            elapsed = time.perf_counter() - start_time
            logger.error(f"[Embedding] FAILED after {elapsed:.2f}s: {e}")
            raise

    async def _embed_batches(
        self,
        batches: list[list[str]],
        headers: dict[str, str] | None,
    ) -> list[list[float]]:
        requests: list[asyncio.Task[list[list[float]]]] = []
        try:
            async with asyncio.timeout(self._timeout_s), asyncio.TaskGroup() as text_requests:
                for batch_num, batch in enumerate(batches, start=1):
                    await self._places.acquire()
                    request = text_requests.create_task(
                        self._call_embedding_api(batch, batch_num, len(batches), headers)
                    )
                    request.add_done_callback(lambda _request: self._places.release())
                    requests.append(request)
        except TimeoutError as exc:
            raise TimeoutError(
                f"{len(batches)} batches not embedded within {self._timeout_s}s"
            ) from exc
        except builtins.ExceptionGroup as failures:
            raise failures.exceptions[0]
        return [embedding for request in requests for embedding in request.result()]

    async def _post(self, texts: list[str], headers: dict[str, str] | None) -> httpx.Response:
        return await self._client.post(
            self._embeddings_url,
            headers=headers,
            json={"model": self._model, "input": texts}
        )

    async def _post_with_second_try(
        self,
        texts: list[str],
        batch_num: int,
        headers: dict[str, str] | None,
    ) -> httpx.Response:
        try:
            response = await self._post(texts, headers)
            if response.status_code not in TEMPORARY_FAILURE_STATUSES:
                return response
            failure = f"status={response.status_code}"
        except httpx.TransportError as exc:
            failure = type(exc).__name__
        logger.warning(f"[Embedding] Batch {batch_num} is sent once more after {failure}")
        return await self._post(texts, headers)

    async def _call_embedding_api(
        self,
        texts: list[str],
        batch_num: int,
        total_batches: int,
        headers: dict[str, str] | None,
    ) -> list[list[float]]:
        """Call the OpenAI-compatible /v1/embeddings API."""
        batch_start_time = time.perf_counter()

        response = await self._post_with_second_try(texts, batch_num, headers)

        batch_elapsed = time.perf_counter() - batch_start_time

        if response.status_code != 200:
            logger.error(
                f"[Embedding] Batch {batch_num} FAILED after {batch_elapsed:.2f}s: "
                f"status={response.status_code} endpoint={redact_url(self._embeddings_url)}"
            )
            logger.debug("[Embedding] Upstream error body: %s", response.text)
            raise RuntimeError(f"embedding upstream status {response.status_code}")

        data = response.json()
        # OpenAI format: {"data": [{"embedding": [...], "index": 0}, ...]}
        embeddings = [item["embedding"] for item in sorted(data["data"], key=lambda x: x["index"])]

        logger.debug(
            f"[Embedding] Batch {batch_num}/{total_batches}: "
            f"{len(texts)} texts in {batch_elapsed:.2f}s"
        )

        return embeddings

    def embed_single(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        result = self([text])
        return result[0] if result else []
