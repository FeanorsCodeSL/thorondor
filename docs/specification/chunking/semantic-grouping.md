# Semantic grouping
[Chunking](README.md) · [System specification](../README.md)

How cleaned text becomes segments, and how the optimizer groups segments into chunks inside the orchestrator. Read it before you change `orchestrator/chunking/cluster_semantic.py` or `orchestrator/chunking/recursive_splitter.py`. When the optimizer does not run, [Fallbacks](fallbacks.md) applies.

## Flow

`ClusterSemanticChunker.split_text_with_metadata` is asynchronous and runs these steps:

1. `RecursiveCharacterTextSplitter` cuts the text into segments of at most `initial_segment_tokens` tokens, without overlap ([Segments](#segments)).
2. A text of one segment becomes one chunk (`cluster-semantic-single`), without an embedding request.
3. A text of more than `CHUNKER_MAX_SEGMENTS_DP` segments leaves this flow for the [neighbor comparison](fallbacks.md#neighbor-comparison). The count is checked before any vector is requested.
4. `EmbeddingClient.embed_array` awaits one `float32` vector per segment on the orchestrator's event loop, converting each batch response immediately into a `float32` NumPy array before returning so concurrent pages do not retain Python float lists ([Embedding requests](embedding-requests.md)).
5. `_compute_dp_groupings` runs on a dedicated single-worker `ThreadPoolExecutor(max_workers=1, thread_name_prefix="chunker-dp")`: `_compute_similarity_matrix` normalizes the `float32` vectors in place and multiplies them into a `float32` matrix of pairwise cosine similarities, `_dynamic_programming_chunking` finds the split with the highest total reward using incremental per-run reward accumulation ([Reward and limits](#reward-and-limits)), and the matrix and vectors are released before returning.
6. Each group becomes one `ChunkResult` with exact offsets and token count.

Serializing step 5 on a single-worker executor guarantees that at most one similarity matrix exists in memory at any time, even when multiple pages run concurrently under `CHUNK_CONCURRENCY` or when a caller cancels its wait.

## Segments

`DEFAULT_SEPARATORS` in `orchestrator/chunking/recursive_splitter.py` tries these separators in order:

1. Paragraph break (`\n\n`) and line break (`\n`)
2. Latin sentence and clause punctuation: `. `, `! `, `? `, `; `, `, `
3. CJK sentence and clause punctuation: `。`, `！`, `？`, `；`, `、`, `，`
4. Space (` `)
5. Single characters (`""`)

- The splitter cuts at the first separator that occurs in the text and keeps the separator at the end of the piece before it.
- A piece over the size is cut again with the separators that follow in the list.
- Consecutive pieces within the size are merged up to the size.

A segment is never cut again after this step.

## Reward and limits

- The reward of a group is the sum of the similarities of every pair of segments in it. A group of one segment has the reward `0`.
- No group exceeds `max_chunk_tokens`.
- Only the last group may be smaller than `min_chunk_tokens`.
- The reward grows with the number of pairs, so with positive similarities the optimizer prefers large groups, and `max_chunk_tokens` decides many boundaries.

Reward sums are accumulated incrementally per run in a 1D `float64` array and discarded when the run ends, so no reward state outlives its similarity matrix; `test_dynamic_programming_reward_cache_is_per_matrix` in `orchestrator/tests/test_cluster_semantic.py` checks this isolation.

[Deployment](../deployment/README.md) holds the defaults of `CHUNKER_MAX_SEGMENTS_DP` and `REWARD_CACHE_MAX_SIZE`. The sizes, separators and token counter come from the [strategy version](strategy-versions-and-golden-files.md).

## Limits

- A token is counted by `count_tokens` in `orchestrator/text_tokens.py`: each CJK, Kana or Hangul code point counts as one token, and each maximal contiguous run of non-whitespace non-CJK characters counts as one token. It is not a model tokenizer, so sizes bound model input approximately.
- Words that only tabs separate contain no separator of the list before `""`. A piece of such words over the segment size is cut between characters.
- Each page's vectors are kept as a compact `float32` NumPy array (~30 MiB for 7,692 segments at 1,024 dimensions), and the similarity matrix takes 4 bytes per pair (~381 MiB for 10,000 segments). Because vectors are stored as `float32` arrays per batch and the single-worker `chunker-dp` executor allows at most one similarity matrix at a time, peak memory stays well below `ORCHESTRATOR_MEM_LIMIT` (`1536m`) even with `CHUNK_CONCURRENCY=4`.
- The same text with the same vectors gives the same chunks (`test_determinism` in `orchestrator/tests/test_cluster_semantic.py`).

## Decision

- [Chunk boundaries are optimized with dynamic programming](../../adr/0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [The minimum chunk size is a soft limit](../../adr/0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [The reward cache lives for one run](../../adr/0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](../../adr/0419-vectors-and-matrix-are-released-early.md)
- [The chunker is a first-party implementation of a published algorithm](../../adr/0422-the-chunker-is-a-first-party-implementation.md); [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) names the paper and the licenses.
- [Chunking runs in-process asynchronously with bounded DP memory](../../adr/0425-chunking-runs-in-process-asynchronously.md)
- [Tokens count Unicode words and CJK characters](../../adr/0426-tokens-count-unicode-words-and-cjk-characters.md)
