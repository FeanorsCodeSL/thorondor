# Chunking
[System specification](../README.md)

How the standalone chunking service splits a text into semantic chunks, and the HTTP contract it offers. Read this page before you change segmentation, grouping, fallbacks, strategy versions or chunk offsets. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under [Architectural decisions](#architectural-decisions).

## What it owns

- The FastAPI service in `semantic-chunking-service/`, its image and its HTTP contract: `POST /chunk` and `GET /health`.
- The registered strategy versions, the golden files and the script that regenerates them.
- The request that asks an embedding server for vectors.

Other capabilities own what surrounds it: [Search](../search/README.md) owns the orchestrator's client of the service and evidence identity, [Deployment](../deployment/README.md) owns the environment variables and the Compose services, and [URL safety](../url-safety/README.md) owns the networks.

## How it behaves

- A caller sends one text and receives its chunks in text order, each with its word count, offsets and metadata ([Chunk request and response](chunk-request-and-response.md)).
- The service cuts the text into small segments, embeds them, and groups adjacent segments so that the similarity inside the chunks is as high as the size limits allow ([Semantic grouping](semantic-grouping.md)).
- It embeds through an OpenAI-compatible server and loads no model. The batches of all texts run in parallel, up to one limit for the process, and each text has a limited time ([Embedding requests](embedding-requests.md)).
- It still answers with chunks when the embedding server fails, when the text has too many segments for the optimizer, and when no split satisfies the limits; `chunk_strategy` and `embedding_degraded` name the path it took ([Fallbacks](fallbacks.md)).
- `source_type` selects how the text is prepared. With `ORCHESTRATOR_MARKDOWN`, which the orchestrator sends, each chunk is an exact slice of the text ([Offsets and exact mode](offsets-and-exact-mode.md)).
- A strategy version pins the sizes, and golden files pin the boundaries ([Strategy versions and golden files](strategy-versions-and-golden-files.md)).

The service stores nothing between requests. It closes its embedding client when it stops. Its container runs Uvicorn on port `8000` as the user `appuser`, and the Docker health check requests `/health`.

## Where to change it

| Change | Start in |
|---|---|
| A request or response field, or the text limit | `semantic-chunking-service/chunking/models.py` |
| A route, a status code, or how a token is counted (`_length`) | `semantic-chunking-service/chunking/app.py` |
| A strategy version, its sizes, or a check on `params` | `semantic-chunking-service/chunking/strategies.py` |
| How a text is cut into segments | `semantic-chunking-service/chunking/recursive_splitter.py` |
| Grouping, a fallback, or the offsets of a chunk | `semantic-chunking-service/chunking/cluster_semantic.py` |
| The preparation of a source type | `semantic-chunking-service/chunking/textprep.py` |
| The embedding request | `semantic-chunking-service/chunking/embedding_function.py` |
| Request IDs and the redaction of a logged URL | `semantic-chunking-service/chunking/observability.py` |
| An environment variable of the service | `semantic-chunking-service/chunking/settings.py`, then [Deployment](../deployment/README.md) |
| The image | `semantic-chunking-service/Dockerfile` |

A change that moves a chunk boundary needs a new strategy version: read [Strategy versions and golden files](strategy-versions-and-golden-files.md) first.

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Chunk request and response](chunk-request-and-response.md) | `semantic-chunking-service/chunking/app.py`, `semantic-chunking-service/chunking/models.py` | `semantic-chunking-service/tests/test_app.py` |
| [Semantic grouping](semantic-grouping.md) | `semantic-chunking-service/chunking/cluster_semantic.py`, `semantic-chunking-service/chunking/recursive_splitter.py` | `semantic-chunking-service/tests/test_cluster_semantic.py`, `semantic-chunking-service/tests/test_recursive_splitter.py` |
| [Embedding requests](embedding-requests.md) | `semantic-chunking-service/chunking/embedding_function.py`, `semantic-chunking-service/chunking/observability.py` | `semantic-chunking-service/tests/test_embedding_function.py`, `semantic-chunking-service/tests/test_app.py`, `semantic-chunking-service/tests/test_parity.py` |
| [Fallbacks](fallbacks.md) | `semantic-chunking-service/chunking/cluster_semantic.py` | `semantic-chunking-service/tests/test_cluster_semantic.py`, `semantic-chunking-service/tests/test_app.py` |
| [Offsets and exact mode](offsets-and-exact-mode.md) | `semantic-chunking-service/chunking/textprep.py`, `semantic-chunking-service/chunking/cluster_semantic.py` | `semantic-chunking-service/tests/test_app.py`, `semantic-chunking-service/tests/test_cluster_semantic.py` |
| [Strategy versions and golden files](strategy-versions-and-golden-files.md) | `semantic-chunking-service/chunking/strategies.py`, `scripts/gen_cluster_semantic_golden.py` | `semantic-chunking-service/tests/test_parity.py`, `semantic-chunking-service/tests/test_cluster_semantic.py` |
| Startup settings | `semantic-chunking-service/chunking/settings.py` | `semantic-chunking-service/tests/test_settings.py` |

Run the suite with `python -m pytest semantic-chunking-service/tests -q`. The [verification playbook](../../agents/verify.md#chunking-service-alone) starts the service alone and shows the answer to expect without an embedding server.

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A failed embedding request still returns chunks, with `embedding_degraded` `true` | Run the [service alone](../../agents/verify.md#chunking-service-alone) with an unreachable embedding server | `test_embedding_failure_surfaces_fallback_marker` in `semantic-chunking-service/tests/test_app.py` |
| A failed batch, or one that outlasts the time of its text, degrades only that text | Send two texts at once and refuse the batches of one | `test_failed_batch_degrades_only_its_text` and `test_text_that_outlasts_its_time_degrades_alone` in `semantic-chunking-service/tests/test_app.py` |
| Simultaneous requests share one limit of open embedding requests, and each keeps its own vectors | Send three texts of ten batches at once with a limit of four | `test_simultaneous_requests_share_the_configured_embedding_limit` in `semantic-chunking-service/tests/test_app.py` |
| In exact mode every chunk equals `text[start_index:end_index]` | Send `source_type` `ORCHESTRATOR_MARKDOWN` and slice the text | `test_orchestrator_markdown_returns_exact_source_slices` in `semantic-chunking-service/tests/test_app.py` |
| A fallback in exact mode keeps the exact slices | The same request without an embedding server | `test_orchestrator_markdown_fallback_preserves_exact_source_slices` in `semantic-chunking-service/tests/test_app.py` |
| A chunk whose offsets are not proved exact has `verbatim` `false` | Make the span check of the splitter fail | `test_offset_invariant_failure_degrades_to_non_verbatim` in `semantic-chunking-service/tests/test_cluster_semantic.py` |
| The optimizer uses the similarities, not only the sizes | Compare its groups with the groups by size | `test_dynamic_programming_uses_similarity_matrix_not_greedy_max_cap` in `semantic-chunking-service/tests/test_cluster_semantic.py` |
| Above `CHUNKER_MAX_SEGMENTS_DP` segments no similarity matrix is allocated | Lower the limit and make the matrix function raise | `test_oom_guard_skips_similarity_matrix_above_cap_and_matrix_is_float32` in `semantic-chunking-service/tests/test_cluster_semantic.py` |
| The sizes of `cluster-semantic@1` do not change | Read the registry | `test_cluster_semantic_at_1_params_are_pinned` in `semantic-chunking-service/tests/test_cluster_semantic.py` |
| The boundaries equal the golden files | Run `semantic-chunking-service/tests/test_parity.py` | `test_golden_parity` and `test_mixed_interleaved_topics_golden_parity_differs_from_greedy_max_cap` in `semantic-chunking-service/tests/test_parity.py` |
| The boundaries do not depend on `EMBEDDING_CONCURRENCY` | Compare the golden files with a limit of one and of four | `test_golden_boundaries_do_not_depend_on_the_embedding_concurrency` in `semantic-chunking-service/tests/test_parity.py` |
| The request metadata and the strategy version are on every chunk | Send `metadata` and read a chunk | `test_chunk_happy_path_passes_metadata_and_version` in `semantic-chunking-service/tests/test_app.py` |
| Contradictory sizes and an unknown strategy version return `400` | Send them | `test_invalid_chunk_param_relationships_are_400` and `test_unknown_strategy_version_is_400` in `semantic-chunking-service/tests/test_app.py` |
| A text over the limit returns `422` | Send 200,001 characters | `test_oversized_chunk_text_is_422` in `semantic-chunking-service/tests/test_app.py` |
| `/health` never touches the embedding client | Request `/health` without an embedding server | `test_health_is_process_only` in `semantic-chunking-service/tests/test_app.py` |

## Surface

The service listens on HTTP port `8000` of its container. [URL safety](../url-safety/README.md) says which networks reach it.

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `POST /chunk` | None: the service reads no credential, and it ignores the bearer token that the orchestrator sends when `CHUNKER_API_KEY` is set | Sends the segments to the embedding server when the text has at least two; stores nothing | `200` with the chunks, `400`, `422` or `500` ([fields and error bodies](chunk-request-and-response.md)) |
| `GET /health` | None | None | `200` with `{"status":"ok"}` when the process answers. It never contacts the embedding server; [Agent interface](../agent-interface/README.md) owns this rule for every service |
| `GET /docs`, `GET /redoc`, `GET /openapi.json` | None | None | `200` with the API description that FastAPI generates |

The orchestrator calls `POST /chunk` during a [search](../search/README.md). No agent-facing route or tool exposes the service.

## Architectural decisions

- [Chunk boundaries are optimized with dynamic programming](../../adr/0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [Chunking runs as a separate service](../../adr/0401-chunking-runs-as-a-separate-service.md)
- [The chunking service loads no embedding model](../../adr/0402-chunking-service-loads-no-embedding-model.md)
- [A large text compares only neighboring segments](../../adr/0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](../../adr/0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](../../adr/0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](../../adr/0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](../../adr/0407-limits-without-a-solution-group-by-size.md)
- [A token is a whitespace-separated word](../../adr/0408-a-token-is-a-whitespace-separated-word.md)
- [A strategy version pins chunk boundaries](../../adr/0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 words](../../adr/0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 words](../../adr/0411-minimum-and-segment-size-are-50-words.md)
- [The minimum chunk size is a soft limit](../../adr/0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [Contradictory sizes are rejected](../../adr/0413-contradictory-sizes-are-rejected.md)
- [The text of a chunk request is limited to 200,000 characters](../../adr/0414-chunk-text-is-limited-to-200000-characters.md)
- [The source type selects the text preparation](../../adr/0415-the-source-type-selects-the-text-preparation.md)
- [Request metadata is copied without interpretation](../../adr/0416-request-metadata-is-copied-without-interpretation.md)
- [The chunk handler is synchronous](../../adr/0417-the-chunk-handler-is-synchronous.md)
- [The reward cache lives for one run](../../adr/0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](../../adr/0419-vectors-and-matrix-are-released-early.md)
- [The embedding endpoint is a full base URL](../../adr/0420-the-embedding-endpoint-is-a-full-base-url.md)
- [The chunker is a first-party implementation of a published algorithm](../../adr/0422-the-chunker-is-a-first-party-implementation.md)
- [Embedding batches run in parallel over one HTTP client](../../adr/0423-embedding-batches-run-in-parallel-over-one-client.md)
- [A batch gets a second try after a momentary failure](../../adr/0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)

## Topics

- [Chunk request and response](chunk-request-and-response.md): the fields, checks, status codes and error bodies of `POST /chunk`.
- [Semantic grouping](semantic-grouping.md): how a text becomes segments, and segments become chunks.
- [Embedding requests](embedding-requests.md): the URL, batches, headers and failures of the call to the embedding server.
- [Fallbacks](fallbacks.md): when the optimizer does not run, what replaces it, and how the response says so.
- [Offsets and exact mode](offsets-and-exact-mode.md): the text preparation per source type, and what `start_index`, `end_index` and `verbatim` mean.
- [Strategy versions and golden files](strategy-versions-and-golden-files.md): what a version pins, when a new one is needed, and how the golden files are regenerated.
