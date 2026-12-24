import asyncio
import hashlib
import threading

import anyio
import numpy as np
import pytest

from orchestrator.chunking.base import ChunkResult
from orchestrator.chunking.cluster_semantic import ClusterSemanticChunker
from orchestrator.chunking.recursive_splitter import RecursiveCharacterTextSplitter
from orchestrator.chunking.strategies import (
    DEFAULT_STRATEGY_VERSION,
    registered_strategies,
    resolve_strategy,
)
from orchestrator.text_tokens import count_tokens


async def fake_embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[:16]
        out.append((vector / (np.linalg.norm(vector) or 1)).tolist())
    return out


def test_chunkresult_len_and_repr():
    chunk = ChunkResult(text="hello world", start_index=0, end_index=11, token_count=2)
    assert len(chunk) == 11
    assert "tokens=2" in repr(chunk)


def test_cluster_semantic_at_2_is_sole_production_strategy_and_params_are_pinned():
    assert registered_strategies() == frozenset({"cluster-semantic@2"})
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    assert params.max_chunk_tokens == 400
    assert params.min_chunk_tokens == 50
    assert params.initial_segment_tokens == 50

    with pytest.raises(KeyError):
        resolve_strategy("cluster-semantic@1")
    with pytest.raises(KeyError):
        resolve_strategy("unknown@9")
    with pytest.raises(ValueError):
        resolve_strategy("cluster-semantic@2", {"max_chunk_tokens": 40, "min_chunk_tokens": 60})
    with pytest.raises(ValueError):
        resolve_strategy(
            "cluster-semantic@2", {"max_chunk_tokens": 40, "initial_segment_tokens": 60}
        )


def test_single_segment_returns_one_chunk_without_embedding():
    called = False

    async def fail_if_called(_texts):
        nonlocal called
        called = True
        raise AssertionError("single segment must not call embedder")

    async def exercise():
        chunker = ClusterSemanticChunker(fail_if_called, max_chunk_size=400)
        try:
            return await chunker.split_text_with_metadata("one short line", preserve_offsets=True)
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)

    assert called is False
    assert len(out) == 1
    assert out[0].text == "one short line"
    assert out[0].chunk_strategy == "cluster-semantic-single"
    assert out[0].verbatim is True
    assert (out[0].start_index, out[0].end_index) == (0, len("one short line"))


def test_determinism():
    async def exercise():
        chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=40)
        text = "Alpha beta gamma. " * 50
        try:
            first = [c.text for c in await chunker.split_text_with_metadata(text)]
            second = [c.text for c in await chunker.split_text_with_metadata(text)]
            return first, second
        finally:
            await chunker.aclose()

    first, second = anyio.run(exercise)
    assert first == second and len(first) >= 2


def test_oom_guard_uses_greedy_semantic_and_skips_similarity_matrix(monkeypatch):
    called = False
    original_compute = ClusterSemanticChunker._compute_similarity_matrix

    def fail_if_called(self, embeddings):
        nonlocal called
        called = True
        raise AssertionError("similarity matrix must not be allocated above max_segments_dp")

    monkeypatch.setattr(ClusterSemanticChunker, "_compute_similarity_matrix", fail_if_called)
    text = "word " * 200

    async def exercise():
        chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=40, max_segments_dp=3)
        try:
            return await chunker.split_text_with_metadata(text, preserve_offsets=True)
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)
    matrix = original_compute(ClusterSemanticChunker(fake_embed), [[1.0, 0.0], [0.0, 1.0]])

    assert called is False
    assert out
    assert all(item.chunk_strategy == "cluster-semantic-greedy-semantic" for item in out)
    assert all(item.embedding_degraded is False for item in out)
    assert all(item.verbatim is True for item in out)
    assert all(item.text == text[item.start_index : item.end_index] for item in out)
    assert matrix.dtype == np.float32
    assert matrix.nbytes == 2 * 2 * 4


def test_embedding_failure_falls_back_to_token_chunking_with_exact_spans():
    async def boom(_texts):
        raise RuntimeError("embed down")

    text = "word " * 100

    async def exercise():
        chunker = ClusterSemanticChunker(boom, max_chunk_size=40)
        try:
            return await chunker.split_text_with_metadata(text, preserve_offsets=True)
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)

    assert len(out) >= 1
    assert all(item.chunk_strategy == "cluster-semantic-greedy-token" for item in out)
    assert all(item.embedding_degraded is True for item in out)
    assert all(item.verbatim is True for item in out)
    assert all(item.text == text[item.start_index : item.end_index] for item in out)


def test_caller_cancellation_during_embedding_propagates_instead_of_degrading():
    started = asyncio.Event()

    async def slow_embed(_texts):
        started.set()
        await asyncio.Event().wait()

    async def exercise():
        chunker = ClusterSemanticChunker(slow_embed, max_chunk_size=40)
        try:
            task = asyncio.create_task(chunker.split_text_with_metadata("word " * 100))
            await started.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            await chunker.aclose()

    anyio.run(exercise)


def test_offset_invariant_failure_degrades_to_non_verbatim(monkeypatch):
    def fail(_self, _text):
        raise ValueError("not contiguous")

    monkeypatch.setattr(RecursiveCharacterTextSplitter, "split_text_with_spans", fail)

    async def exercise():
        chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=40)
        try:
            return await chunker.split_text_with_metadata(
                "Alpha beta gamma. " * 20, preserve_offsets=True
            )
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)

    assert out
    assert all(item.verbatim is False for item in out)


@pytest.mark.parametrize(
    "text",
    [
        "abcdefghij",
        "东京气候温暖湿润，四季分明。京都古寺众多，风景优美。",
        "Hello世界Test测试123",
    ],
)
def test_exact_chunk_token_count_matches_emitted_slice(text):
    async def exercise():
        chunker = ClusterSemanticChunker(
            fake_embed,
            max_chunk_size=20,
            min_chunk_size=1,
            initial_segment_size=3,
        )
        try:
            return await chunker.split_text_with_metadata(text, preserve_offsets=True)
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)

    assert out
    assert "".join(item.text for item in out) == text
    assert all(item.token_count == count_tokens(item.text) for item in out)


def test_exact_chunk_builder_discards_whitespace_only_groups():
    out = ClusterSemanticChunker(fake_embed)._build_chunk_results(
        ["\n\n"],
        [(0, 1)],
        [(0, 2)],
        [0],
        "\n\n",
    )

    assert out == []


def test_dynamic_programming_valve_3_uses_greedy_fallback_for_pathological_lengths():
    chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=10, min_chunk_size=9)
    groupings = chunker._dynamic_programming_chunking(
        ["alpha", "bravo", "charlie"],
        np.eye(3, dtype=np.float32),
        [4, 4, 4],
    )

    assert groupings == [(0, 2), (2, 3)]


def test_dynamic_programming_uses_similarity_matrix_not_greedy_max_cap():
    chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=4, min_chunk_size=1)
    segments = ["alpha", "bravo", "charlie", "delta"]
    lengths = [2, 2, 2, 2]
    similarity_matrix = np.eye(4, dtype=np.float32)
    similarity_matrix[1, 2] = 10.0
    similarity_matrix[2, 1] = 10.0

    groupings = chunker._dynamic_programming_chunking(segments, similarity_matrix, lengths)

    assert chunker._greedy_fallback_chunking(lengths) == [(0, 2), (2, 4)]
    assert groupings == [(0, 1), (1, 3), (3, 4)]


def test_dynamic_programming_reward_cache_is_per_matrix():
    chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=4, min_chunk_size=1)
    segments = ["alpha", "bravo", "charlie", "delta"]
    lengths = [2, 2, 2, 2]
    first = np.eye(4, dtype=np.float32)
    first[0, 1] = first[1, 0] = 10.0
    first[2, 3] = first[3, 2] = 10.0
    second = np.eye(4, dtype=np.float32)
    second[1, 2] = second[2, 1] = 10.0

    assert chunker._dynamic_programming_chunking(segments, first, lengths) == [(0, 2), (2, 4)]
    assert chunker._dynamic_programming_chunking(segments, second, lengths) == [
        (0, 1),
        (1, 3),
        (3, 4),
    ]


def test_greedy_fallback_respects_max_except_lone_oversized_segment():
    chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=10, min_chunk_size=1)

    assert chunker._greedy_fallback_chunking([3, 4, 5, 2]) == [(0, 2), (2, 4)]
    assert chunker._greedy_fallback_chunking([12, 3]) == [(0, 1), (1, 2)]


def test_greedy_semantic_places_boundary_on_clear_topic_shift():
    segments = ["eagle cliff", "eagle nest", "quantum gate", "quantum qubit"]
    positions = [(0, 11), (12, 22), (23, 35), (36, 49)]
    lengths = [2, 2, 2, 2]

    async def topic_embed(texts):
        return [[1.0, 0.0] if "eagle" in text else [0.0, 1.0] for text in texts]

    async def exercise():
        chunker = ClusterSemanticChunker(topic_embed, max_chunk_size=10, min_chunk_size=1)
        try:
            return await chunker._greedy_semantic_chunking(segments, positions, lengths)
        finally:
            await chunker.aclose()

    out = anyio.run(exercise)

    assert [item.segment_indices for item in out] == [[0, 1], [2, 3]]


def test_dp_executor_serializes_concurrent_and_cancelled_calls_to_one_matrix():
    from concurrent.futures import ThreadPoolExecutor

    lock = threading.Lock()
    active = 0
    peak = 0
    calls = 0
    thread_names: list[str] = []
    first_entered = threading.Event()
    release_first = threading.Event()
    second_entered = threading.Event()

    class _ObservedSingleWorkerExecutor(ThreadPoolExecutor):
        def __init__(self) -> None:
            super().__init__(max_workers=1, thread_name_prefix="chunker-dp")

        def submit(self, fn, /, *args, **kwargs):
            def wrapped(*inner_args, **inner_kwargs):
                nonlocal active, peak, calls
                with lock:
                    calls += 1
                    call_number = calls
                    active += 1
                    peak = max(peak, active)
                    thread_names.append(threading.current_thread().name)
                try:
                    if call_number == 1:
                        first_entered.set()
                        release_first.wait(timeout=5.0)
                    else:
                        second_entered.set()
                    return fn(*inner_args, **inner_kwargs)
                finally:
                    with lock:
                        active -= 1

            return super().submit(wrapped, *args, **kwargs)

    executor = _ObservedSingleWorkerExecutor()

    async def exercise():
        chunker = ClusterSemanticChunker(
            fake_embed,
            max_chunk_size=40,
            initial_segment_size=10,
            dp_executor=executor,
        )
        text = "Alpha beta gamma delta. " * 20
        try:
            first_task = asyncio.create_task(chunker.split_text_with_metadata(text))
            while not first_entered.is_set():
                await asyncio.sleep(0)
            first_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first_task

            second_task = asyncio.create_task(chunker.split_text_with_metadata(text))
            for _ in range(5):
                await asyncio.sleep(0)
            assert not second_entered.is_set()

            release_first.set()
            second_result = await second_task
            assert second_result
        finally:
            release_first.set()
            await chunker.aclose()
            executor.shutdown(wait=True)

    anyio.run(exercise)

    assert calls == 2
    assert peak == 1
    assert all(name.startswith("chunker-dp") for name in thread_names)


def test_cluster_semantic_prefers_float32_embed_array_without_python_float_lists():
    used_embed_array = False

    class _ArrayEmbedder:
        async def embed_array(self, texts: list[str]) -> np.ndarray:
            nonlocal used_embed_array
            used_embed_array = True
            rows = np.zeros((len(texts), 8), dtype=np.float32)
            rows[:, 0] = 1.0
            return rows

        async def embed(self, texts: list[str]) -> list[list[float]]:
            raise AssertionError("embed_array should be preferred over Python float lists")

    async def exercise():
        chunker = ClusterSemanticChunker(_ArrayEmbedder(), max_chunk_size=40, initial_segment_size=10)
        try:
            return await chunker.split_text_with_metadata("Alpha beta gamma delta. " * 20, preserve_offsets=True)
        finally:
            await chunker.aclose()

    chunks = anyio.run(exercise)

    assert used_embed_array is True
    assert chunks
    assert all(chunk.chunk_strategy == "cluster-semantic-dp" for chunk in chunks)


def test_large_spaceless_text_does_not_starve_concurrent_chunking():
    import time

    async def fast_array_embed(texts: list[str]) -> np.ndarray:
        rng = np.random.default_rng(7)
        return rng.standard_normal((len(texts), 16), dtype=np.float32)

    class _ArrayEmbedder:
        async def embed_array(self, texts: list[str]) -> np.ndarray:
            return await fast_array_embed(texts)

    async def exercise():
        chunker = ClusterSemanticChunker(
            _ArrayEmbedder(),
            max_chunk_size=400,
            min_chunk_size=50,
            initial_segment_size=50,
        )
        spaceless = "A" * 100_000
        normal = ("Alpha beta gamma delta epsilon. " * 40).strip()
        try:
            started = time.perf_counter()
            big_task = asyncio.create_task(
                chunker.split_text_with_metadata(spaceless, preserve_offsets=True)
            )
            small_task = asyncio.create_task(
                chunker.split_text_with_metadata(normal, preserve_offsets=True)
            )
            big_chunks, small_chunks = await asyncio.gather(big_task, small_task)
            elapsed = time.perf_counter() - started
            return big_chunks, small_chunks, elapsed
        finally:
            await chunker.aclose()

    big_chunks, small_chunks, elapsed = anyio.run(exercise)

    assert big_chunks
    assert small_chunks
    assert all(chunk.chunk_strategy == "cluster-semantic-dp" for chunk in big_chunks)
    assert all(chunk.chunk_strategy == "cluster-semantic-dp" for chunk in small_chunks)
    assert elapsed < 3.0


def test_token_offsets_are_within_input():
    text = "Alpha beta gamma. " * 20

    async def exercise():
        chunker = ClusterSemanticChunker(fake_embed, max_chunk_size=40)
        try:
            return await chunker.split_text_with_metadata(text)
        finally:
            await chunker.aclose()

    for chunk in anyio.run(exercise):
        assert 0 <= chunk.start_index <= chunk.end_index <= len(text)
