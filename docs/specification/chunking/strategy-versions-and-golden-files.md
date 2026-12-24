# Strategy versions and golden files
[Chunking](README.md) · [System specification](../README.md)

What a strategy version pins, startup validation, and how the golden files that guard `cluster-semantic@2` and offline historical `cluster-semantic@1` parity are read and regenerated. Read it before any change that can move a chunk boundary.

## Strategy versions

`_STRATEGIES` in `orchestrator/chunking/strategies.py` registers the sole production strategy version with its sizes (in [tokens](semantic-grouping.md#limits)), separators and token counter:

| Version | `max_chunk_tokens` | `min_chunk_tokens` | `initial_segment_tokens` | Token counter | Separators |
|---|---|---|---|---|---|
| `cluster-semantic@2` | 400 | 50 | 50 | `count_tokens` (`orchestrator/text_tokens.py`) | `DEFAULT_SEPARATORS` (includes CJK `。`, `！`, `？`, `；`, `、`, `，`) |

- `CHUNKER_DEFAULT_STRATEGY_VERSION` selects the strategy loaded by `orchestrator/pipeline_seams.py`.
- `orchestrator/settings.py` validates `CHUNKER_DEFAULT_STRATEGY_VERSION` against `registered_strategies()` at startup and refuses unknown names as well as retired `cluster-semantic@1`.
- `LEGACY_CLUSTER_SEMANTIC_V1` retains the whitespace token counter (`count_whitespace_tokens`) and `LEGACY_SEPARATORS` strictly for offline historical parity tests in `orchestrator/tests/test_chunking_parity.py`.

## When a version is needed

A change that moves the boundaries of a registered strategy becomes a new version. Such changes include sizes, token counting, separators, reward calculation, size limits and fallback grouping.

## Golden files

The files in `orchestrator/tests/golden/` hold reviewed chunks for fixed texts using deterministic stub vectors:

| File | Text and vectors | What it pins | Read by, in `orchestrator/tests/test_chunking_parity.py` |
|---|---|---|---|
| `cluster_semantic@2.json` | Two blocks of repeated English sentences, hash-derived vectors | Latin boundaries decided by size under `cluster-semantic@2` | `test_cluster_semantic_v2_golden_parity` |
| `cluster_semantic@2-mixed-topics.json` | Four alternating sentences across two topics, topic vectors | Boundaries decided by similarity differing from greedy max cap | `test_cluster_semantic_v2_mixed_topics_golden_parity_differs_from_greedy_max_cap` |
| `cluster_semantic@2-cjk.json` | Four unspaced Chinese sentences across two topics with `。` and `，`, topic vectors | CJK punctuation splitting, Unicode token counts and exact verbatim offsets | `test_cluster_semantic_v2_cjk_golden_parity_and_verbatim_spans` |
| `cluster_semantic@1.json`, `cluster_semantic@1-mixed-topics.json` | Historical `@1` Latin fixtures | Offline regression parity against `LEGACY_CLUSTER_SEMANTIC_V1` | `test_historical_cluster_semantic_v1_offline_parity` |

`test_cluster_semantic_at_2_is_sole_production_strategy_and_params_are_pinned` in `orchestrator/tests/test_cluster_semantic.py` pins the production registry and parameter sizes.

## Regenerate the golden files

Regenerate `cluster_semantic@2*.json` only to accept an intentional boundary change. A failing parity test alone is no reason to run the generator.

1. Run the script from the repository root:

   ```powershell
   python scripts/gen_cluster_semantic_golden.py
   ```

2. Review `git diff orchestrator/tests/golden`. Without a change to chunking behavior the diff is empty.
3. Run `python -m pytest orchestrator/tests/test_chunking_parity.py -q`.

`scripts/gen_cluster_semantic_golden.py` and `orchestrator/tests/test_chunking_parity.py` share the same texts, sizes and stub vectors; update them together.

## Decision

- [A strategy version pins chunk boundaries](../../adr/0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 tokens](../../adr/0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 tokens](../../adr/0411-minimum-and-segment-size-are-50-words.md)
- [Tokens count Unicode words and CJK characters](../../adr/0426-tokens-count-unicode-words-and-cjk-characters.md)
