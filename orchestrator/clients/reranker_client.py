"""Reranker client."""
import asyncio
import json
import logging
import math

import httpx

from ..observability import request_id_headers
from ..types import Chunk, RerankerTelemetry, RerankOutcome, ScoreComponent, ScoredChunk

RERANKER_STRATEGY = "external-reranker@1"
RERANKER_FLOOR_STRATEGY = "reranker-partial-floor@1"
SCORE_FIELDS = ("score", "relevance_score", "rank_score")

logger = logging.getLogger(__name__)


class RerankerUnavailable(Exception):
    def __init__(self, message: str, telemetry: RerankerTelemetry | None = None) -> None:
        super().__init__(message)
        self.telemetry = telemetry or RerankerTelemetry()


class _BatchError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _extract_score(item: dict[str, object]) -> float:
    for field in SCORE_FIELDS:
        if field in item:
            raw_score = item[field]
            if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
                raise _BatchError("invalid_score")
            score = float(raw_score)
            if not math.isfinite(score):
                raise _BatchError("invalid_score")
            return score
    raise _BatchError("missing_score")


def _extract_index(item: dict[str, object], position: int) -> int:
    if "index" not in item:
        return position
    raw_index = item["index"]
    if isinstance(raw_index, bool) or not isinstance(raw_index, int):
        raise _BatchError("invalid_index")
    return raw_index


def _failure_reason(exc: Exception) -> str:
    if isinstance(exc, _BatchError):
        return exc.reason
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(exc, httpx.TransportError):
        return "transport_error"
    if isinstance(exc, httpx.HTTPError):
        return "http_error"
    if isinstance(exc, json.JSONDecodeError):
        return "invalid_json"
    return "malformed_response"


class RerankerClient:
    enforces_stage_deadline = True

    def __init__(
        self,
        endpoint: str,
        model: str,
        path: str,
        batch_size: int,
        timeout_s: float,
        stage_timeout_s: float,
        client: httpx.AsyncClient | None = None,
        api_key: str | None = None,
    ) -> None:
        if isinstance(batch_size, bool) or batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ValueError("timeout_s must be a finite number > 0")
        if (
            isinstance(stage_timeout_s, bool)
            or not math.isfinite(stage_timeout_s)
            or stage_timeout_s <= 0
        ):
            raise ValueError("stage_timeout_s must be a finite number > 0")
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.path = path if path.startswith("/") else f"/{path}"
        self.api_key = api_key
        self.batch_size = batch_size
        self.timeout_s = timeout_s
        self.stage_timeout_s = stage_timeout_s
        self._client = client or httpx.AsyncClient(
            timeout=timeout_s,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _log_batch_failure(self, batch_index: int, reason: str) -> None:
        logger.warning(
            "reranker_batch_failed",
            extra={
                "event": "reranker_batch_failed",
                "batch_index": batch_index,
                "reason": reason,
            },
        )

    async def rerank(self, query: str, chunks: list[Chunk]) -> RerankOutcome:
        if not chunks:
            return RerankOutcome([], RerankerTelemetry(), RERANKER_STRATEGY)
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else None
        headers = request_id_headers(headers)
        loop = asyncio.get_running_loop()
        ends_at = loop.time() + self.stage_timeout_s
        scored: list[ScoredChunk] = []
        scored_indexes: set[int] = set()
        scored_values: list[float] = []
        batches = 0
        batches_failed = 0

        for batch_index, offset in enumerate(range(0, len(chunks), self.batch_size)):
            now = loop.time()
            if now >= ends_at:
                break
            batch = chunks[offset : offset + self.batch_size]
            batches += 1
            batch_deadline = min(ends_at, now + self.timeout_s)
            try:
                async with asyncio.timeout_at(batch_deadline):
                    response = await self._client.post(
                        f"{self.endpoint}{self.path}",
                        headers=headers,
                        json={
                            "query": query,
                            "documents": [c.text for c in batch],
                            "model": self.model,
                        },
                    )
                    if response.status_code != 200:
                        raise _BatchError(f"status_{response.status_code}")
                    batch_scored, batch_indexes, batch_scores = self._parse_payload(
                        response.json(),
                        chunks,
                        offset,
                        len(batch),
                    )
                scored.extend(batch_scored)
                scored_indexes.update(batch_indexes)
                scored_values.extend(batch_scores)
            except Exception as exc:
                batches_failed += 1
                self._log_batch_failure(batch_index, _failure_reason(exc))

        if not scored:
            raise RerankerUnavailable(
                "no usable reranker results",
                RerankerTelemetry(
                    batches=batches,
                    batches_failed=batches_failed,
                ),
            )

        floor_filled = False
        if len(scored) < len(chunks):
            floor_score = min(scored_values) - 1.0
            scored.extend(
                ScoredChunk(
                    chunk,
                    floor_score,
                    (
                        ScoreComponent(
                            "reranker_floor",
                            floor_score,
                            RERANKER_FLOOR_STRATEGY,
                        ),
                    ),
                )
                for index, chunk in enumerate(chunks)
                if index not in scored_indexes
            )
            floor_filled = True
        return RerankOutcome(
            scored,
            RerankerTelemetry(
                batches=batches,
                batches_failed=batches_failed,
                floor_filled=floor_filled,
                scored_count=len(scored_indexes),
            ),
            RERANKER_STRATEGY,
        )

    def _parse_payload(
        self,
        payload: object,
        chunks: list[Chunk],
        offset: int,
        batch_len: int,
    ) -> tuple[list[ScoredChunk], set[int], list[float]]:
        if not isinstance(payload, dict):
            raise _BatchError("malformed_response")
        results = payload.get("results", payload.get("data", []))
        if not isinstance(results, list) or not results:
            raise _BatchError("empty_results")

        scored: list[ScoredChunk] = []
        scored_indexes: set[int] = set()
        scored_values: list[float] = []
        for position, item in enumerate(results):
            if not isinstance(item, dict):
                raise _BatchError("malformed_item")
            score = _extract_score(item)
            local_index = _extract_index(item, position)
            if not 0 <= local_index < batch_len:
                continue
            index = offset + local_index
            if index in scored_indexes:
                continue
            scored.append(
                ScoredChunk(
                    chunks[index],
                    score,
                    (ScoreComponent("reranker", score, RERANKER_STRATEGY),),
                )
            )
            scored_indexes.add(index)
            scored_values.append(score)

        if not scored:
            raise _BatchError("no_usable_results")
        return scored, scored_indexes, scored_values
