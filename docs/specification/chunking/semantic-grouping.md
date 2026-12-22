# Semantic grouping
[Chunking](README.md) · [System specification](../README.md)

How a prepared text becomes segments, and how the optimizer groups the segments into chunks. Read it before you change `semantic-chunking-service/chunking/cluster_semantic.py` or `semantic-chunking-service/chunking/recursive_splitter.py`. When the optimizer does not run, [Fallbacks](fallbacks.md) applies.

## Flow

`ClusterSemanticChunker.split_text_with_metadata` runs these steps:

1. `RecursiveCharacterTextSplitter` cuts the text into segments of at most `initial_segment_tokens` tokens, without overlap ([Segments](#segments)).
2. A text of one segment becomes one chunk, without an embedding request.
3. A text of more than `CHUNKER_MAX_SEGMENTS_DP` segments leaves this flow for the [neighbor comparison](fallbacks.md#neighbor-comparison). The count is checked before any vector is requested.
4. The [embedding server](embedding-requests.md) returns one vector per segment.
5. `_compute_similarity_matrix` normalizes the vectors and multiplies them into a `float32` matrix that holds the cosine similarity of every pair of segments.
6. `_dynamic_programming_chunking` finds the split into groups of adjacent segments with the highest total reward ([Reward and limits](#reward-and-limits)).
7. The matrix and the vectors are released, and each group becomes one chunk.

## Segments

The splitter tries these separators in order: paragraph break, line break, `. `, `! `, `? `, `; `, `, `, space, and last every single character.

- It cuts at the first separator that occurs in the text and keeps the separator at the end of the piece before it.
- A piece over the size is cut again with the separators that follow in the list.
- Consecutive pieces within the size are merged up to the size.

A segment is never cut again after this step.

## Reward and limits

- The reward of a group is the sum of the similarities of every pair of segments in it. A group of one segment has the reward `0`.
- No group exceeds `max_chunk_tokens`.
- Only the last group may be smaller than `min_chunk_tokens`.
- The reward grows with the number of pairs, so with positive similarities the optimizer prefers large groups, and `max_chunk_tokens` decides many boundaries.

Rewards are cached for one run, in a cache of at most `REWARD_CACHE_MAX_SIZE` entries. The cache must not outlive the run, because a reward belongs to the matrix of that run; `test_dynamic_programming_reward_cache_is_per_matrix` in `semantic-chunking-service/tests/test_cluster_semantic.py` checks it.

[Deployment](../deployment/README.md) holds the defaults of both variables. The sizes come from the [strategy version](strategy-versions-and-golden-files.md) and from `params`.

## Limits

- A token is a whitespace-separated word (`_length` in `semantic-chunking-service/chunking/app.py`), not a token of a model, so a size limit bounds the input of a model only approximately.
- In a script that puts no spaces between words, a whole paragraph counts as one token. Up to `initial_segment_tokens` such paragraphs form one segment.
- Words that only tabs separate contain no separator of the list. A piece of such words over the segment size is cut between characters, also inside a word.
- The matrix takes 4 bytes per pair: 400 MB for 10,000 segments.
- The same text with the same vectors gives the same chunks (`test_determinism` in `semantic-chunking-service/tests/test_cluster_semantic.py`).

## Decision

- [Chunk boundaries are optimized with dynamic programming](../../adr/0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [A token is a whitespace-separated word](../../adr/0408-a-token-is-a-whitespace-separated-word.md)
- [The minimum chunk size is a soft limit](../../adr/0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [The reward cache lives for one run](../../adr/0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](../../adr/0419-vectors-and-matrix-are-released-early.md)
- [The chunker is a first-party implementation of a published algorithm](../../adr/0422-the-chunker-is-a-first-party-implementation.md); [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) names the paper and the licenses.
