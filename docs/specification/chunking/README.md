# Chunking
[System specification](../README.md)

How in-process semantic chunking inside the orchestrator splits cleaned Markdown into semantic chunks. Read this page before you change segmentation, grouping, fallbacks, strategy versions or chunk offsets. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under [Architectural decisions](#architectural-decisions).

## What it owns

- The in-process chunking package in `orchestrator/chunking/`: `base.py`, `recursive_splitter.py`, `strategies.py`, `embedding_client.py`, `cluster_semantic.py`, `service.py` and `__init__.py`.
- The registered production strategy version (`cluster-semantic@2`), the golden files in `orchestrator/tests/golden/` and `scripts/gen_cluster_semantic_golden.py`.
- The asynchronous embedding client that calls an OpenAI-compatible embedding server on the orchestrator's event loop.

Other capabilities own what surrounds it: [Search](../search/README.md) owns the search pipeline, the shared tokenizer `orchestrator/text_tokens.py` and evidence identity, [Deployment](../deployment/README.md) owns the environment variables and container memory limits, and [URL safety](../url-safety/README.md) owns the networks.

## How it behaves

- `InProcessSemanticChunker` implements `SemanticChunker` inside the orchestrator: it shortens texts over 200,000 characters, bounds concurrent page chunking to `CHUNK_CONCURRENCY`, enforces `CHUNK_TIMEOUT_S`, verifies exact verbatim spans and computes `document_id`, `evidence_id` and `section_heading`.
- `ClusterSemanticChunker` cuts the text into small segments, awaits segment vectors from `EmbeddingClient`, and offloads NumPy similarity-matrix and dynamic-programming optimization onto a single-worker `ThreadPoolExecutor` (`chunker-dp`) so at most one similarity matrix exists in memory at any time ([Semantic grouping](semantic-grouping.md)).
- `EmbeddingClient` embeds through an OpenAI-compatible server and loads no model. Batches across all pages run concurrently on the orchestrator's `asyncio` event loop over one `httpx.AsyncClient`, capped by a process-wide `asyncio.Semaphore(EMBEDDING_CONCURRENCY)`, with a per-text deadline of `EMBEDDING_TIMEOUT_S` ([Embedding requests](embedding-requests.md)).
- Chunking still produces exact verbatim chunks when the embedding server fails, when a text exceeds `CHUNKER_MAX_SEGMENTS_DP` segments, or when no split satisfies the limits; `chunk_strategy` and `embedding_degraded` report the path taken ([Fallbacks](fallbacks.md)).
- Every production chunking call runs in exact mode, verifying that each chunk equals `text[start_index:end_index]` ([Offsets and exact mode](offsets-and-exact-mode.md)).
- `cluster-semantic@2` is the sole production strategy version; it uses Unicode/CJK token counting and CJK sentence/clause separators, validated at startup, and golden files guard its boundaries ([Strategy versions and golden files](strategy-versions-and-golden-files.md)).

The chunker stores nothing between calls and shuts down its DP worker executor and `httpx.AsyncClient` when `PipelineDeps.aclose` runs.

## Where to change it

| Change | Start in |
|---|---|
| Page concurrency, `CHUNK_TIMEOUT_S`, 200,000-character shortening, span verification or section headings | `orchestrator/chunking/service.py` |
| Strategy version, sizes or parameter validation | `orchestrator/chunking/strategies.py` |
| How text is cut into segments or separator hierarchy | `orchestrator/chunking/recursive_splitter.py` |
| Grouping, DP worker serialization, fallbacks or chunk results | `orchestrator/chunking/cluster_semantic.py` |
| Chunk result dataclass and embedder protocol | `orchestrator/chunking/base.py` |
| Embedding HTTP requests, batching, concurrency or retries | `orchestrator/chunking/embedding_client.py` |
| Shared Unicode/CJK token counter | `orchestrator/text_tokens.py` |
| Chunking and embedding environment variables | `orchestrator/settings.py`, `orchestrator/pipeline_seams.py`, then [Deployment](../deployment/README.md) |

A change that moves a chunk boundary needs a new strategy version: read [Strategy versions and golden files](strategy-versions-and-golden-files.md) first.

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| In-process service, limits and span verification | `orchestrator/chunking/service.py`, `orchestrator/chunking/base.py` | `orchestrator/tests/test_chunking_service.py`, `orchestrator/tests/test_chunk_stage.py` |
| [Semantic grouping](semantic-grouping.md) | `orchestrator/chunking/cluster_semantic.py`, `orchestrator/chunking/recursive_splitter.py` | `orchestrator/tests/test_cluster_semantic.py`, `orchestrator/tests/test_recursive_splitter.py` |
| [Embedding requests](embedding-requests.md) | `orchestrator/chunking/embedding_client.py` | `orchestrator/tests/test_embedding_client.py`, `orchestrator/tests/test_chunking_service.py`, `orchestrator/tests/test_http_client_reuse.py` |
| [Fallbacks](fallbacks.md) | `orchestrator/chunking/cluster_semantic.py` | `orchestrator/tests/test_cluster_semantic.py`, `orchestrator/tests/test_chunking_service.py` |
| [Offsets and exact mode](offsets-and-exact-mode.md) | `orchestrator/chunking/cluster_semantic.py`, `orchestrator/chunking/service.py` | `orchestrator/tests/test_chunking_service.py`, `orchestrator/tests/test_cluster_semantic.py` |
| [Strategy versions and golden files](strategy-versions-and-golden-files.md) | `orchestrator/chunking/strategies.py`, `scripts/gen_cluster_semantic_golden.py` | `orchestrator/tests/test_chunking_parity.py`, `orchestrator/tests/test_cluster_semantic.py` |
| Startup settings and wiring | `orchestrator/settings.py`, `orchestrator/pipeline_seams.py` | `orchestrator/tests/test_settings.py` |

Run the chunking tests inside the orchestrator suite with `python -m pytest orchestrator/tests -q`.

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A failed embedding request returns exact verbatim chunks with `embedding_degraded` `true` | Run chunking against a failing or unreachable embedding server | `test_embedding_failure_falls_back_to_token_chunking_with_exact_spans` in `orchestrator/tests/test_cluster_semantic.py`, `test_failed_embedding_batch_degrades_only_its_page_and_preserves_exact_spans` in `orchestrator/tests/test_chunking_service.py` |
| A failed or timed-out embedding batch degrades only its page | Chunk two pages concurrently and fail or stall one page's batches | `test_failed_embedding_batch_degrades_only_its_page_and_preserves_exact_spans` and `test_embedding_timeout_degrades_only_timed_out_page` in `orchestrator/tests/test_chunking_service.py` |
| Concurrent calls share `EMBEDDING_CONCURRENCY` and preserve `X-Request-ID` per caller | Run concurrent embedding calls above the concurrency cap | `test_simultaneous_texts_share_the_limit_and_keep_their_order_and_request_id` in `orchestrator/tests/test_embedding_client.py` |
| At most one DP similarity matrix runs at a time, even after caller cancellation | Cancel an active DP call and submit another immediately | `test_dp_executor_serializes_concurrent_and_cancelled_calls_to_one_matrix` in `orchestrator/tests/test_cluster_semantic.py` |
| In exact mode every chunk equals `text[start_index:end_index]` and matches `count_tokens` | Chunk Latin, Unicode and CJK text and verify every slice | `test_in_process_chunker_returns_exact_source_slices_end_to_end` in `orchestrator/tests/test_chunking_service.py`, `test_exact_chunk_token_count_matches_emitted_slice` in `orchestrator/tests/test_cluster_semantic.py` |
| A chunk whose offsets are not proved exact has `verbatim` `false` and no `evidence_id` | Fail the span check or emit a mismatched span | `test_offset_invariant_failure_degrades_to_non_verbatim` in `orchestrator/tests/test_cluster_semantic.py`, `test_mismatched_or_unmarked_chunks_cannot_receive_evidence_ids` in `orchestrator/tests/test_chunking_service.py` |
| The optimizer uses the similarities, not only the sizes | Compare DP groupings with greedy size groupings | `test_dynamic_programming_uses_similarity_matrix_not_greedy_max_cap` in `orchestrator/tests/test_cluster_semantic.py` |
| Above `CHUNKER_MAX_SEGMENTS_DP` segments no similarity matrix is allocated | Lower `max_segments_dp` and fail if matrix allocation runs | `test_oom_guard_uses_greedy_semantic_and_skips_similarity_matrix` in `orchestrator/tests/test_cluster_semantic.py` |
| `cluster-semantic@2` is the sole production strategy and `cluster-semantic@1` is rejected at startup | Inspect the production registry and load settings with `cluster-semantic@1` | `test_cluster_semantic_at_2_is_sole_production_strategy_and_params_are_pinned` in `orchestrator/tests/test_cluster_semantic.py`, `test_invalid_resource_policy_rejected` in `orchestrator/tests/test_settings.py` |
| Boundaries match the `cluster-semantic@2` Latin and CJK golden files and historical `@1` offline parity | Run `orchestrator/tests/test_chunking_parity.py` | `test_cluster_semantic_v2_golden_parity`, `test_cluster_semantic_v2_mixed_topics_golden_parity_differs_from_greedy_max_cap`, `test_cluster_semantic_v2_cjk_golden_parity_and_verbatim_spans` and `test_historical_cluster_semantic_v1_offline_parity` in `orchestrator/tests/test_chunking_parity.py` |
| Boundaries do not depend on `EMBEDDING_CONCURRENCY` | Compare golden parity at concurrency 1 and 4 | `test_golden_boundaries_do_not_depend_on_embedding_concurrency` in `orchestrator/tests/test_chunking_parity.py` |

## Surface

Chunking runs in-process behind the `SemanticChunker` protocol in `orchestrator/interfaces.py` and exposes no HTTP route of its own. The orchestrator calls `InProcessSemanticChunker.chunk` during a [search](../search/README.md).

## Architectural decisions

- [Chunk boundaries are optimized with dynamic programming](../../adr/0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [Chunking loads no embedding model](../../adr/0402-chunking-service-loads-no-embedding-model.md)
- [A large text compares only neighboring segments](../../adr/0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](../../adr/0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](../../adr/0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](../../adr/0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](../../adr/0407-limits-without-a-solution-group-by-size.md)
- [A strategy version pins chunk boundaries](../../adr/0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 tokens](../../adr/0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 tokens](../../adr/0411-minimum-and-segment-size-are-50-words.md)
- [The minimum chunk size is a soft limit](../../adr/0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [The reward cache lives for one run](../../adr/0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](../../adr/0419-vectors-and-matrix-are-released-early.md)
- [The embedding endpoint is a full base URL](../../adr/0420-the-embedding-endpoint-is-a-full-base-url.md)
- [The chunker is a first-party implementation of a published algorithm](../../adr/0422-the-chunker-is-a-first-party-implementation.md)
- [A batch gets a second try after a momentary failure](../../adr/0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)
- [Chunking runs in-process asynchronously with bounded DP memory](../../adr/0425-chunking-runs-in-process-asynchronously.md)
- [Tokens count Unicode words and CJK characters](../../adr/0426-tokens-count-unicode-words-and-cjk-characters.md)

## Topics

- [Semantic grouping](semantic-grouping.md): how text becomes segments, and segments become chunks with bounded DP concurrency.
- [Embedding requests](embedding-requests.md): the URL, async batching, concurrency, headers, retries and failures of the call to the embedding server.
- [Fallbacks](fallbacks.md): when the optimizer does not run, what replaces it, and how chunks report it.
- [Offsets and exact mode](offsets-and-exact-mode.md): exact verbatim slicing, 200,000-character shortening, and what `start_index`, `end_index` and `verbatim` mean.
- [Strategy versions and golden files](strategy-versions-and-golden-files.md): what `cluster-semantic@2` pins, how startup validation works, and how the golden files are regenerated.
