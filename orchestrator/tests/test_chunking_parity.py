import asyncio
import hashlib
import json
import pathlib

import anyio
import httpx
import numpy as np
import pytest

from orchestrator.chunking.cluster_semantic import ClusterSemanticChunker
from orchestrator.chunking.embedding_client import EmbeddingClient
from orchestrator.chunking.strategies import (
    DEFAULT_STRATEGY_VERSION,
    LEGACY_CLUSTER_SEMANTIC_V1,
    resolve_strategy,
)
from orchestrator.text_tokens import count_tokens

GOLDEN_DIR = pathlib.Path(__file__).parent / "golden"
V2_GOLDEN = GOLDEN_DIR / "cluster_semantic@2.json"
V2_MIXED_GOLDEN = GOLDEN_DIR / "cluster_semantic@2-mixed-topics.json"
V2_CJK_GOLDEN = GOLDEN_DIR / "cluster_semantic@2-cjk.json"
V1_GOLDEN = GOLDEN_DIR / "cluster_semantic@1.json"
V1_MIXED_GOLDEN = GOLDEN_DIR / "cluster_semantic@1-mixed-topics.json"

CJK_TEXT = (
    "雄鹰在高山峭壁上盘旋，锐利的目光俯瞰着幽深的峡谷。"
    "清晨的寒风吹过雪峰，雄鹰展翅滑翔寻找岩石间的猎物。"
    "量子比特在低温超导电路中叠加，量子门精确旋转相位。"
    "研究人员校准量子纠错编码，降低噪声对量子电路的干扰。"
)


async def _fake_embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[:16]
        out.append((vector / (np.linalg.norm(vector) or 1)).tolist())
    return out


async def _topic_embed(texts: list[str]) -> list[list[float]]:
    return [[1.0, 0.0] if "eagle" in text.lower() else [0.0, 1.0] for text in texts]


async def _cjk_topic_embed(texts: list[str]) -> list[list[float]]:
    return [[1.0, 0.0] if "雄鹰" in text else [0.0, 1.0] for text in texts]


async def _run_baseline(embed, params):
    text = "The eagle soared. " * 30 + "\n\n" + "Markets fell sharply. " * 30
    chunker = ClusterSemanticChunker(
        embed,
        max_chunk_size=60,
        min_chunk_size=10,
        initial_segment_size=params.initial_segment_tokens,
        length_function=params.length_function,
        separators=params.separators,
    )
    try:
        chunks = await chunker.split_text_with_metadata(text)
    finally:
        await chunker.aclose()
    return [{"text": chunk.text, "tokens": chunk.token_count} for chunk in chunks]


async def _run_mixed_topics(embed, params):
    text = (
        "Eagle scans bright cliffs. "
        "Quantum gates rotate phases. "
        "Eagle guards high nests. "
        "Quantum circuits bind qubits."
    )
    chunker = ClusterSemanticChunker(
        embed,
        max_chunk_size=8,
        min_chunk_size=1,
        initial_segment_size=4,
        length_function=params.length_function,
        separators=params.separators,
    )
    try:
        chunks = await chunker.split_text_with_metadata(text)
    finally:
        await chunker.aclose()
    return [
        {"text": chunk.text, "tokens": chunk.token_count, "segments": chunk.segment_indices}
        for chunk in chunks
    ]


async def _run_cjk(embed, params):
    chunker = ClusterSemanticChunker(
        embed,
        max_chunk_size=60,
        min_chunk_size=20,
        initial_segment_size=30,
        length_function=params.length_function,
        separators=params.separators,
    )
    try:
        chunks = await chunker.split_text_with_metadata(CJK_TEXT, preserve_offsets=True)
    finally:
        await chunker.aclose()
    return [
        {
            "text": chunk.text,
            "tokens": chunk.token_count,
            "start_index": chunk.start_index,
            "end_index": chunk.end_index,
            "segments": chunk.segment_indices,
        }
        for chunk in chunks
    ]


def test_cluster_semantic_v2_golden_parity():
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    out = anyio.run(_run_baseline, _fake_embed, params)
    assert out == json.loads(V2_GOLDEN.read_text(encoding="utf-8"))


def test_cluster_semantic_v2_mixed_topics_golden_parity_differs_from_greedy_max_cap():
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    out = anyio.run(_run_mixed_topics, _topic_embed, params)
    assert out == json.loads(V2_MIXED_GOLDEN.read_text(encoding="utf-8"))
    assert [item["segments"] for item in out] != [[0, 1], [2, 3]]


def test_cluster_semantic_v2_cjk_golden_parity_and_verbatim_spans():
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    out = anyio.run(_run_cjk, _cjk_topic_embed, params)

    assert out == json.loads(V2_CJK_GOLDEN.read_text(encoding="utf-8"))
    assert len(out) == 2
    assert "".join(item["text"] for item in out) == CJK_TEXT
    for item in out:
        assert item["text"] == CJK_TEXT[item["start_index"] : item["end_index"]]
        assert item["tokens"] == count_tokens(item["text"])


def test_historical_cluster_semantic_v1_offline_parity():
    baseline = anyio.run(_run_baseline, _fake_embed, LEGACY_CLUSTER_SEMANTIC_V1)
    mixed = anyio.run(_run_mixed_topics, _topic_embed, LEGACY_CLUSTER_SEMANTIC_V1)

    assert baseline == json.loads(V1_GOLDEN.read_text(encoding="utf-8"))
    assert mixed == json.loads(V1_MIXED_GOLDEN.read_text(encoding="utf-8"))


@pytest.mark.parametrize("concurrency", [1, 4])
@pytest.mark.parametrize(
    ("runner", "embed", "golden"),
    [
        (_run_baseline, _fake_embed, V2_GOLDEN),
        (_run_mixed_topics, _topic_embed, V2_MIXED_GOLDEN),
        (_run_cjk, _cjk_topic_embed, V2_CJK_GOLDEN),
    ],
    ids=["repeated-topics", "mixed-topics", "cjk"],
)
def test_golden_boundaries_do_not_depend_on_embedding_concurrency(
    runner, embed, golden, concurrency
):
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    active = 0
    peak = 0

    async def exercise():
        nonlocal active, peak
        reached_limit = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal active, peak
            texts = json.loads(request.content)["input"]
            active += 1
            peak = max(peak, active)
            if peak >= concurrency:
                reached_limit.set()
            if concurrency > 1 and not reached_limit.is_set():
                await reached_limit.wait()
            await asyncio.sleep(0)
            vectors = await embed(texts)
            active -= 1
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": idx, "embedding": vec} for idx, vec in enumerate(vectors)
                    ][::-1]
                },
            )

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        embedding_client = EmbeddingClient(
            endpoint="http://h:1",
            model="m",
            batch_size=1,
            timeout_s=60.0,
            concurrency=concurrency,
            client=http_client,
        )
        try:
            return await runner(embedding_client, params)
        finally:
            await embedding_client.aclose()
            await http_client.aclose()

    out = anyio.run(exercise)

    assert out == json.loads(golden.read_text(encoding="utf-8"))
    assert peak == concurrency
