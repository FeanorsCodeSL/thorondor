from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from orchestrator.chunking.cluster_semantic import ClusterSemanticChunker
from orchestrator.chunking.strategies import DEFAULT_STRATEGY_VERSION, resolve_strategy

GOLDEN_DIR = ROOT / "orchestrator" / "tests" / "golden"

CJK_TEXT = (
    "雄鹰在高山峭壁上盘旋，锐利的目光俯瞰着幽深的峡谷。"
    "清晨的寒风吹过雪峰，雄鹰展翅滑翔寻找岩石间的猎物。"
    "量子比特在低温超导电路中叠加，量子门精确旋转相位。"
    "研究人员校准量子纠错编码，降低噪声对量子电路的干扰。"
)


async def fake_embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[:16]
        out.append((vector / (np.linalg.norm(vector) or 1)).tolist())
    return out


async def topic_embed(texts: list[str]) -> list[list[float]]:
    return [
        [1.0, 0.0] if "eagle" in text.lower() else [0.0, 1.0]
        for text in texts
    ]


async def cjk_topic_embed(texts: list[str]) -> list[list[float]]:
    return [
        [1.0, 0.0] if "雄鹰" in text else [0.0, 1.0]
        for text in texts
    ]


async def baseline_golden() -> list[dict[str, object]]:
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    text = "The eagle soared. " * 30 + "\n\n" + "Markets fell sharply. " * 30
    chunker = ClusterSemanticChunker(
        fake_embed,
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


async def mixed_topics_golden() -> list[dict[str, object]]:
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    text = (
        "Eagle scans bright cliffs. "
        "Quantum gates rotate phases. "
        "Eagle guards high nests. "
        "Quantum circuits bind qubits."
    )
    chunker = ClusterSemanticChunker(
        topic_embed,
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


async def cjk_golden() -> list[dict[str, object]]:
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    chunker = ClusterSemanticChunker(
        cjk_topic_embed,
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


def write_json(path: Path, value: object) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


async def _generate_all() -> None:
    write_json(GOLDEN_DIR / "cluster_semantic@2.json", await baseline_golden())
    write_json(GOLDEN_DIR / "cluster_semantic@2-mixed-topics.json", await mixed_topics_golden())
    write_json(GOLDEN_DIR / "cluster_semantic@2-cjk.json", await cjk_golden())


def main() -> int:
    asyncio.run(_generate_all())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
