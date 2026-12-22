import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
import os
import threading

import httpx
import numpy as np
import pytest

os.environ["LOG_LEVEL"] = "INFO"
os.environ["CHUNKER_DEFAULT_STRATEGY_VERSION"] = "cluster-semantic@1"
os.environ["EMBEDDING_ENDPOINT"] = "http://localhost:9"
os.environ["EMBEDDING_MODEL"] = "test-model"
os.environ["EMBEDDING_API_KEY"] = ""
os.environ["EMBEDDING_BATCH_SIZE"] = "64"
os.environ["EMBEDDING_CONCURRENCY"] = "4"
os.environ["EMBEDDING_TIMEOUT_S"] = "60"
os.environ["CHUNKER_MAX_SEGMENTS_DP"] = "10000"
os.environ["REWARD_CACHE_MAX_SIZE"] = "100000"

STALL_LIMIT_S = 5.0
SETTLE_S = 0.03


def fake_embed(texts):
    out = []
    for text in texts:
        h = hashlib.sha256(text.encode()).digest()
        v = np.frombuffer(h, dtype=np.uint8).astype(np.float32)[:16]
        out.append((v / (np.linalg.norm(v) or 1)).tolist())
    return out


@dataclass(frozen=True, eq=False)
class EmbeddingCall:
    url: str
    model: str
    texts: list[str]
    headers: httpx.Headers
    transport: httpx.BaseTransport | httpx.AsyncBaseTransport


def embedding_response(texts, embed=fake_embed) -> httpx.Response:
    entries = [
        {"index": index, "embedding": vector}
        for index, vector in enumerate(embed(texts))
    ]
    return httpx.Response(200, json={"data": entries[::-1]})


class EmbeddingUpstream:
    def __init__(self):
        self.answer: Callable[[EmbeddingCall], httpx.Response] = (
            lambda call: embedding_response(call.texts)
        )
        self.calls: list[EmbeddingCall] = []
        self.open_calls: list[EmbeddingCall] = []
        self.peak_open_calls = 0
        self._changed = threading.Condition()
        self._released = threading.Event()
        self._stalled = False

    def handle(self, transport, request: httpx.Request) -> httpx.Response:
        call = self._open(transport, request)
        try:
            return self.answer(call)
        finally:
            self._close(call)

    async def handle_async(self, transport, request: httpx.Request) -> httpx.Response:
        call = self._open(transport, request)
        try:
            return await asyncio.to_thread(self.answer, call)
        finally:
            self._close(call)

    def wait_until(self, condition: Callable[[], bool]) -> bool:
        with self._changed:
            if self._stalled:
                return condition()
            reached = self._changed.wait_for(condition, STALL_LIMIT_S)
            self._stalled = not reached
            return reached

    def settle(self, condition: Callable[[], bool] = lambda: False) -> None:
        with self._changed:
            self._changed.wait_for(condition, SETTLE_S)

    def never_answer(self, call: EmbeddingCall) -> httpx.Response:
        self._released.wait(STALL_LIMIT_S)
        return embedding_response(call.texts)

    def release(self) -> None:
        self._released.set()

    def answer_newest_first(self, limit: int, embed=fake_embed):
        def answer(call: EmbeddingCall) -> httpx.Response:
            self.wait_until(lambda: self.peak_open_calls >= limit)
            if call in self.calls[:limit]:
                self.settle(lambda: self.peak_open_calls > limit)
            self.wait_until(lambda: self.open_calls[-1] is call)
            return embedding_response(call.texts, embed)

        return answer

    def _open(self, transport, request: httpx.Request) -> EmbeddingCall:
        body = json.loads(request.content)
        call = EmbeddingCall(
            url=str(request.url),
            model=body["model"],
            texts=body["input"],
            headers=request.headers,
            transport=transport,
        )
        with self._changed:
            self.calls.append(call)
            self.open_calls.append(call)
            self.peak_open_calls = max(self.peak_open_calls, len(self.open_calls))
            self._changed.notify_all()
        return call

    def _close(self, call: EmbeddingCall) -> None:
        with self._changed:
            self.open_calls.remove(call)
            self._changed.notify_all()


@pytest.fixture
def embedding_upstream(monkeypatch):
    upstream = EmbeddingUpstream()

    def handle(transport, request):
        return upstream.handle(transport, request)

    async def handle_async(transport, request):
        return await upstream.handle_async(transport, request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_async)
    yield upstream
    upstream.release()
