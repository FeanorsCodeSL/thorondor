import json
import pathlib

import pytest

from chunking.cluster_semantic import ClusterSemanticChunker
from chunking.embedding_function import EmbeddingFunction
from tests.conftest import fake_embed

GOLDEN = pathlib.Path(__file__).parent / "golden" / "cluster_semantic@1.json"
MIXED_GOLDEN = pathlib.Path(__file__).parent / "golden" / "cluster_semantic@1-mixed-topics.json"


def _topic_embed(texts):
    return [[1.0, 0.0] if "eagle" in text.lower() else [0.0, 1.0] for text in texts]


def _run(embed):
    text = "The eagle soared. " * 30 + "\n\n" + "Markets fell sharply. " * 30
    ch = ClusterSemanticChunker(embed, max_chunk_size=60, min_chunk_size=10)
    return [
        {"text": c.text, "tokens": c.token_count}
        for c in ch.split_text_with_metadata(text)
    ]


def _run_mixed_topics(embed):
    text = (
        "Eagle scans bright cliffs. "
        "Quantum gates rotate phases. "
        "Eagle guards high nests. "
        "Quantum circuits bind qubits."
    )
    ch = ClusterSemanticChunker(
        embed,
        max_chunk_size=8,
        min_chunk_size=1,
        initial_segment_size=4,
    )
    return [
        {"text": c.text, "tokens": c.token_count, "segments": c.segment_indices}
        for c in ch.split_text_with_metadata(text)
    ]


def test_golden_parity():
    assert GOLDEN.exists(), "Missing golden file; generate it deliberately before running parity."
    out = _run(fake_embed)
    assert out == json.loads(
        GOLDEN.read_text()
    ), "Chunking drifted from the golden file — re-chunk deliberately, do not silently update."


def test_mixed_interleaved_topics_golden_parity_differs_from_greedy_max_cap():
    assert MIXED_GOLDEN.exists(), "Missing mixed-topic golden; generate it deliberately."
    out = _run_mixed_topics(_topic_embed)

    assert out == json.loads(MIXED_GOLDEN.read_text())
    assert [item["segments"] for item in out] != [[0, 1], [2, 3]]


@pytest.mark.parametrize("concurrency", [1, 4])
@pytest.mark.parametrize(
    ("run", "embed", "golden"),
    [(_run, fake_embed, GOLDEN), (_run_mixed_topics, _topic_embed, MIXED_GOLDEN)],
    ids=["repeated-topics", "mixed-topics"],
)
def test_golden_boundaries_do_not_depend_on_the_embedding_concurrency(
    embedding_upstream, run, embed, golden, concurrency
):
    embedding_upstream.answer = embedding_upstream.answer_newest_first(concurrency, embed)
    embedding_function = EmbeddingFunction(
        endpoint="http://h:1",
        model="m",
        batch_size=1,
        timeout_s=60,
        concurrency=concurrency,
    )

    assert run(embedding_function) == json.loads(golden.read_text())
    assert embedding_upstream.peak_open_calls == concurrency
