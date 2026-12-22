# Strategy versions and golden files
[Chunking](README.md) · [System specification](../README.md)

What a strategy version pins, when a change needs a new one, and how the golden files that guard `cluster-semantic@1` are read and regenerated. Read it before any change that can move a chunk boundary.

## Strategy versions

`_STRATEGIES` in `semantic-chunking-service/chunking/strategies.py` registers each version with three sizes, in [tokens](semantic-grouping.md#limits):

| Version | `max_chunk_tokens` | `min_chunk_tokens` | `initial_segment_tokens` |
|---|---|---|---|
| `cluster-semantic@1` | 400 | 50 | 50 |

- A request selects a version with `strategy_version`. Without one, `CHUNKER_DEFAULT_STRATEGY_VERSION` applies.
- The default is not checked at startup. With a name that is not registered, `/health` is `ok` and every request that gives no version returns `400`.
- The response and the `metadata` of every chunk carry the version, so a consumer that stores chunks can see that they come from another version.
- A version selects sizes only. The splitter, the token counter and the algorithm are the same for all versions, so a version that changes one of them also needs code that selects it.

## When a version is needed

A change that moves the boundaries of a registered version normally becomes a new version, and the old one stays as it is. Such changes are a size, the token counter, the separators, the reward, the size limits and the grouping of a fallback.

## Golden files

The files in `semantic-chunking-service/tests/golden/` hold the reviewed chunks of two fixed texts. The vectors come from a stub, so the result does not depend on an embedding model.

| File | Text and vectors | What it pins | Read by, in `semantic-chunking-service/tests/test_parity.py` |
|---|---|---|---|
| `cluster_semantic@1.json` | Two blocks of one repeated sentence, vectors from a hash of the segment | Boundaries that the sizes decide | `test_golden_parity` |
| `cluster_semantic@1-mixed-topics.json` | Four sentences that alternate between two topics, one vector per topic | Boundaries that the similarities decide, which differ from the groups by size | `test_mixed_interleaved_topics_golden_parity_differs_from_greedy_max_cap` |

Both cases call `ClusterSemanticChunker` with their own sizes. The sizes of the registry are pinned by `test_cluster_semantic_at_1_params_are_pinned` in `semantic-chunking-service/tests/test_cluster_semantic.py`.

## Regenerate the golden files

Regenerate them only to accept a change of the boundaries on purpose. A failing parity test alone is no reason to do it.

1. Set the two variables that `semantic-chunking-service/chunking/settings.py` requires at import; the script does not set them. Then run the script from the repository root, in an environment with the packages of `semantic-chunking-service/requirements.txt`:

   ```powershell
   $env:CHUNKER_MAX_SEGMENTS_DP = '10000'; $env:REWARD_CACHE_MAX_SIZE = '100000'
   python scripts/gen_cluster_semantic_golden.py
   ```

2. Review `git diff semantic-chunking-service/tests/golden`. The script overwrites both files. Without a change of the algorithm the diff is empty.
3. Run `python -m pytest semantic-chunking-service/tests/test_parity.py -q`.

The script and `semantic-chunking-service/tests/test_parity.py` each hold their own copy of the two texts, the sizes and the topic vectors. Change them together.

## Decision

- [A strategy version pins chunk boundaries](../../adr/0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 words](../../adr/0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 words](../../adr/0411-minimum-and-segment-size-are-50-words.md)
