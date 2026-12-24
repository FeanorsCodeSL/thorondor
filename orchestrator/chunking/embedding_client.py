import asyncio
import builtins
import logging
import math
import time
from urllib.parse import urlparse, urlunparse

import httpx
import numpy as np

from ..observability import redact_url, request_id_headers

logger = logging.getLogger(__name__)

TEMPORARY_FAILURE_STATUSES = frozenset({502, 503, 504})


def _normalize_embedding_endpoint(endpoint: str) -> str:
    raw = endpoint.strip().rstrip("/")
    parsed = urlparse(raw if "://" in raw else f"http://{raw}")
    if not parsed.hostname:
        raise ValueError(f"EMBEDDING_ENDPOINT URL is missing hostname: {endpoint}")
    return urlunparse(
        (
            parsed.scheme or "http",
            parsed.netloc,
            parsed.path.rstrip("/"),
            "",
            "",
            "",
        )
    ).rstrip("/")


def _embedding_api_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    path = urlparse(base).path.rstrip("/")
    if path.endswith("/embeddings"):
        return base
    if path.endswith("/v1"):
        return f"{base}/embeddings"
    return f"{base}/v1/embeddings"


class EmbeddingClient:
    def __init__(
        self,
        endpoint: str,
        model: str,
        batch_size: int,
        timeout_s: float,
        concurrency: int,
        api_key: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if isinstance(batch_size, bool) or batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if isinstance(concurrency, bool) or concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ValueError("timeout_s must be a finite number > 0")
        self._model = model
        self._batch_size = batch_size
        self._timeout_s = timeout_s
        self._api_key = api_key
        self._base_url = _normalize_embedding_endpoint(endpoint)
        parsed = urlparse(self._base_url)
        self._host = parsed.hostname or self._base_url
        self._embeddings_url = _embedding_api_url(self._base_url)
        self._places = asyncio.Semaphore(concurrency)
        self._client = client or httpx.AsyncClient(
            timeout=None,
            limits=httpx.Limits(
                max_connections=concurrency,
                max_keepalive_connections=concurrency,
            ),
        )
        self._owns_client = client is None

        logger.info(
            "[Embedding] Initialized: model=%s, endpoint=%s, batch_size=%d, concurrency=%d",
            self._model,
            redact_url(self._embeddings_url),
            self._batch_size,
            concurrency,
        )

    @property
    def model(self) -> str:
        return self._model

    @property
    def host(self) -> str:
        return self._host

    @property
    def embeddings_url(self) -> str:
        return self._embeddings_url

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        matrix = await self.embed_array(texts)
        if matrix.size == 0:
            return []
        return matrix.tolist()

    async def embed_array(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)

        batches = [
            texts[start : start + self._batch_size]
            for start in range(0, len(texts), self._batch_size)
        ]
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else None
        headers = request_id_headers(headers)
        logger.info(
            "[Embedding] Processing %d texts in %d batches (batch_size=%d)",
            len(texts),
            len(batches),
            self._batch_size,
        )

        start_time = time.perf_counter()
        try:
            all_embeddings = await self._embed_batches(batches, headers)
            elapsed = time.perf_counter() - start_time
            row_count = int(all_embeddings.shape[0]) if all_embeddings.ndim >= 1 else 0
            if row_count != len(texts):
                logger.warning(
                    "[Embedding] Count mismatch after %.2fs: got %d, expected %d",
                    elapsed,
                    row_count,
                    len(texts),
                )
            embed_dim = int(all_embeddings.shape[1]) if all_embeddings.ndim == 2 else 0
            throughput = len(texts) / elapsed if elapsed > 0 else 0.0
            logger.info(
                "[Embedding] Success: %d embeddings (%d dims) in %.2fs (%.1f texts/sec)",
                row_count,
                embed_dim,
                elapsed,
                throughput,
            )
            return all_embeddings
        except Exception as exc:
            elapsed = time.perf_counter() - start_time
            logger.error("[Embedding] FAILED after %.2fs: %s", elapsed, exc)
            raise

    async def embed_single(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0] if result else []

    async def _embed_batches(
        self,
        batches: list[list[str]],
        headers: dict[str, str] | None,
    ) -> np.ndarray:
        requests: list[asyncio.Task[np.ndarray]] = []
        try:
            async with asyncio.timeout(self._timeout_s), asyncio.TaskGroup() as text_requests:
                for batch_num, batch in enumerate(batches, start=1):
                    await self._places.acquire()
                    try:
                        request = text_requests.create_task(
                            self._call_embedding_api(batch, batch_num, len(batches), headers)
                        )
                    except BaseException:
                        self._places.release()
                        raise
                    request.add_done_callback(lambda _request: self._places.release())
                    requests.append(request)
        except TimeoutError as exc:
            raise TimeoutError(
                f"{len(batches)} batches not embedded within {self._timeout_s}s"
            ) from exc
        except builtins.ExceptionGroup as failures:
            raise failures.exceptions[0] from failures
        batch_arrays = [request.result() for request in requests if request.result().size > 0]
        if not batch_arrays:
            return np.empty((0, 0), dtype=np.float32)
        if len(batch_arrays) == 1:
            return batch_arrays[0]
        return np.vstack(batch_arrays)

    async def _post(
        self,
        texts: list[str],
        headers: dict[str, str] | None,
    ) -> httpx.Response:
        return await self._client.post(
            self._embeddings_url,
            headers=headers,
            json={"model": self._model, "input": texts},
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
        logger.warning("[Embedding] Batch %d is sent once more after %s", batch_num, failure)
        return await self._post(texts, headers)

    async def _call_embedding_api(
        self,
        texts: list[str],
        batch_num: int,
        total_batches: int,
        headers: dict[str, str] | None,
    ) -> np.ndarray:
        batch_start_time = time.perf_counter()
        response = await self._post_with_second_try(texts, batch_num, headers)
        batch_elapsed = time.perf_counter() - batch_start_time

        if response.status_code != 200:
            logger.error(
                "[Embedding] Batch %d FAILED after %.2fs: status=%d endpoint=%s",
                batch_num,
                batch_elapsed,
                response.status_code,
                redact_url(self._embeddings_url),
            )
            logger.debug("[Embedding] Upstream error body: %s", response.text)
            raise RuntimeError(f"embedding upstream status {response.status_code}")

        data = response.json()
        raw_vectors = [
            item["embedding"]
            for item in sorted(data["data"], key=lambda entry: entry["index"])
        ]
        del data
        embeddings = (
            np.asarray(raw_vectors, dtype=np.float32)
            if raw_vectors
            else np.empty((0, 0), dtype=np.float32)
        )
        del raw_vectors
        logger.debug(
            "[Embedding] Batch %d/%d: %d texts in %.2fs",
            batch_num,
            total_batches,
            len(texts),
            batch_elapsed,
        )
        return embeddings
