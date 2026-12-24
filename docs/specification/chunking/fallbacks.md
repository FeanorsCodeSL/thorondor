# Fallbacks
[Chunking](README.md) · [System specification](../README.md)

When the optimizer of [Semantic grouping](semantic-grouping.md) does not make the chunks, what replaces it, and how each chunk reports it. Read it before you change a fallback or interpret `chunk_strategy`.

## Paths

| Condition | Grouping | `chunk_strategy` | `embedding_degraded` |
|---|---|---|---|
| The text has one segment | None: the segment is the chunk | `cluster-semantic-single` | `false` |
| At most `CHUNKER_MAX_SEGMENTS_DP` segments, vectors received | The optimizer | `cluster-semantic-dp` | `false` |
| The same, but no split satisfies the size limits | [By size](#grouping-by-size) | `cluster-semantic-dp` | `false` |
| More than `CHUNKER_MAX_SEGMENTS_DP` segments, vectors received | [Neighbor comparison](#neighbor-comparison) | `cluster-semantic-greedy-semantic` | `false` |
| The embedding request failed, with two or more segments | [By size](#grouping-by-size) | `cluster-semantic-greedy-token` | `true` |
| The text holds only whitespace | None: chunk list is empty | None (page counted in `pages_unchunked`) | `false` |

Each produced `Chunk` carries `chunk_strategy` and `embedding_degraded`; the search pipeline copies the first chunk's `chunk_strategy` and `any(chunk.embedding_degraded)` onto `SearchStats`.

## Flow

1. The segments are counted, and the count selects the optimizer or the neighbor comparison.
2. `EmbeddingClient.embed` awaits the segment vectors ([Embedding requests](embedding-requests.md)). It has failed when it raises any `Exception`, such as `TimeoutError` from `EMBEDDING_TIMEOUT_S`, a refused connection, a status other than `200`, invalid JSON or missing keys, or when the number of vectors differs from the number of segments.
3. After a failure, the segments are grouped by size and marked as degraded (`embedding_degraded=True`).
4. Otherwise the selected path groups them on the `chunker-dp` executor. When the optimizer finds no split, the segments are grouped by size.

## Grouping by size

`_greedy_fallback_chunking` adds segments to a chunk until the next one would exceed `max_chunk_tokens`. It uses no vectors and does not apply `min_chunk_tokens`.

## Neighbor comparison

`_greedy_semantic_chunking` compares each segment only with the next one on the `chunker-dp` executor, so its memory grows with the number of segments and no pairwise matrix is allocated. It starts a new chunk before a segment when one of these holds:

- the segment would make the chunk exceed `max_chunk_tokens`;
- its similarity to the segment before it is below the 25th percentile of all neighbor similarities of the text, and the chunk already holds `min_chunk_tokens`.

## Limits

- The optimizer always finds a split with the sizes of `cluster-semantic@2`. It can fail only when custom overrides make `min_chunk_tokens` plus `initial_segment_tokens` exceed `max_chunk_tokens`.
- Vectors of different lengths are not an embedding failure: the similarity step raises `ValueError`, which fails only that page inside `InProcessSemanticChunker` ([Degraded modes](../search/degraded-modes.md#chunking)).
- The fallback starts when embedding fails, at the latest after `EMBEDDING_TIMEOUT_S`. Keep `EMBEDDING_TIMEOUT_S` below `CHUNK_TIMEOUT_S` so the fallback finishes within the chunk stage deadline (`test_shipped_stack_starts_orchestrator_with_embedding_limits_and_v2_strategy` in `orchestrator/tests/test_settings.py` checks the shipped values).
- Caller cancellation (`asyncio.CancelledError`, such as `CHUNK_TIMEOUT_S` or a route deadline) propagates out of `ClusterSemanticChunker` without triggering token fallback.

## How to check it

- Stop the `embedding` container on the running stack and send a search; `stats.chunk_strategy` is `cluster-semantic-greedy-token` and `stats.embedding_degraded` is `true` ([Verification playbook](../../agents/verify.md#full-stack)).
- `orchestrator/tests/test_cluster_semantic.py` checks each fallback: `test_oom_guard_uses_greedy_semantic_and_skips_similarity_matrix`, `test_embedding_failure_falls_back_to_token_chunking_with_exact_spans`, `test_greedy_semantic_places_boundary_on_clear_topic_shift`, `test_dynamic_programming_valve_3_uses_greedy_fallback_for_pathological_lengths` and `test_greedy_fallback_respects_max_except_lone_oversized_segment`.

## Decision

- [A large text compares only neighboring segments](../../adr/0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](../../adr/0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](../../adr/0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](../../adr/0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](../../adr/0407-limits-without-a-solution-group-by-size.md)
