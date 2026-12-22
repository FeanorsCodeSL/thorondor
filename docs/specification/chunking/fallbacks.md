# Fallbacks
[Chunking](README.md) · [System specification](../README.md)

When the optimizer of [Semantic grouping](semantic-grouping.md) does not make the chunks, what replaces it, and how the response says so. Read it before you change a fallback or interpret `chunk_strategy`.

## Paths

| Condition | Grouping | `chunk_strategy` | `embedding_degraded` |
|---|---|---|---|
| The text has one segment | None: the segment is the chunk | `cluster-semantic-single` | `false` |
| At most `CHUNKER_MAX_SEGMENTS_DP` segments, vectors received | The optimizer | `cluster-semantic-dp` | `false` |
| The same, but no split satisfies the size limits | [By size](#grouping-by-size) | `cluster-semantic-dp` | `false` |
| More than `CHUNKER_MAX_SEGMENTS_DP` segments, vectors received | [Neighbor comparison](#neighbor-comparison) | `cluster-semantic-greedy-semantic` | `false` |
| The embedding request failed, with two or more segments | [By size](#grouping-by-size) | `cluster-semantic-greedy-token` | `true` |
| The text holds only whitespace | None: `chunks` is empty | The strategy version | `false` |

Every path returns `200`. The response and the `metadata` of every chunk carry both fields.

## Flow

1. The segments are counted, and the count selects the optimizer or the neighbor comparison.
2. The [embedding request](embedding-requests.md) is sent. It has failed when it raises any exception, such as the end of `EMBEDDING_TIMEOUT_S`, a refused connection, a status other than `200` or a body of another form, or when the number of vectors differs from the number of segments.
3. After a failure, the segments are grouped by size and marked as degraded.
4. Otherwise the selected path groups them. When the optimizer finds no split, the segments are grouped by size.

## Grouping by size

`_greedy_fallback_chunking` adds segments to a chunk until the next one would exceed `max_chunk_tokens`. It uses no vectors and does not apply `min_chunk_tokens`.

## Neighbor comparison

`_greedy_semantic_chunking` compares each segment only with the next one, so its memory grows with the number of segments and no matrix is allocated. It starts a new chunk before a segment when one of these holds:

- the segment would make the chunk exceed `max_chunk_tokens`;
- its similarity to the segment before it is below the 25th percentile of all neighbor similarities of the text, and the chunk already holds `min_chunk_tokens`.

## Limits

- The optimizer always finds a split with the sizes of `cluster-semantic@1`. It can fail only when `params` makes `min_chunk_tokens` plus `initial_segment_tokens` exceed `max_chunk_tokens`. The response does not mark this path.
- Vectors of different lengths are not an embedding failure: the similarity step raises, and the request returns `500`.
- The fallback starts when the embedding of the text has failed, at the latest after `EMBEDDING_TIMEOUT_S`. A caller that waits for less time gives up before it receives the fallback. The template sets it below `CHUNK_TIMEOUT_S`, the deadline of the orchestrator, which [Search](../search/README.md) owns; no check compares the two (`test_shipped_stack_starts_the_service_with_its_embedding_limits` in `semantic-chunking-service/tests/test_settings.py` compares the shipped values).

## How to check it

- The [verification playbook](../../agents/verify.md#chunking-service-alone) starts the service with an unreachable embedding server; the response has `chunk_strategy` `cluster-semantic-greedy-token`.
- `semantic-chunking-service/tests/test_cluster_semantic.py` forces the others: `test_oom_guard_uses_greedy_semantic`, `test_greedy_semantic_places_boundary_on_clear_topic_shift`, `test_dynamic_programming_valve_3_uses_greedy_fallback_for_pathological_lengths` and `test_greedy_fallback_respects_max_except_lone_oversized_segment`.

## Decision

- [A large text compares only neighboring segments](../../adr/0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](../../adr/0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](../../adr/0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](../../adr/0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](../../adr/0407-limits-without-a-solution-group-by-size.md)
