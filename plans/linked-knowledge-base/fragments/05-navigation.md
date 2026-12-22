# Navigation rows of chunking

## docs/README.md

| If you need to… | Start here |
|---|---|
| Split a text into chunks without the rest of the pipeline | [Chunking](specification/chunking/README.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change how text is split into chunks".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change how text is split into chunks, or a fallback | [Semantic grouping](specification/chunking/semantic-grouping.md), [Fallbacks](specification/chunking/fallbacks.md) | `semantic-chunking-service/chunking/cluster_semantic.py`, `semantic-chunking-service/chunking/recursive_splitter.py` | `semantic-chunking-service/tests/test_cluster_semantic.py`, `semantic-chunking-service/tests/test_recursive_splitter.py`, `semantic-chunking-service/tests/test_parity.py` |
| Change the contract of `POST /chunk` | [Chunk request and response](specification/chunking/chunk-request-and-response.md) | `semantic-chunking-service/chunking/app.py`, `semantic-chunking-service/chunking/models.py` | `semantic-chunking-service/tests/test_app.py`, `orchestrator/tests/test_chunker_client.py` |
| Add a strategy version or regenerate the golden files | [Strategy versions and golden files](specification/chunking/strategy-versions-and-golden-files.md) | `semantic-chunking-service/chunking/strategies.py`, `scripts/gen_cluster_semantic_golden.py` | `semantic-chunking-service/tests/test_parity.py` |
| Connect another embedding server | [Embedding requests](specification/chunking/embedding-requests.md) | `semantic-chunking-service/chunking/embedding_function.py` | `semantic-chunking-service/tests/test_embedding_function.py` |

## docs/specification/README.md

The capability row and the journeys stay as they are.

## docs/specification/implementation.md

The four rows of chunking stay as they are.

## docs/specification/references.md

| Question | Material |
|---|---|
| What does `POST /chunk` accept and return? | [Chunk request and response](chunking/chunk-request-and-response.md) |
| When does a change to chunking need a new strategy version, and how are the golden files regenerated? | [Strategy versions and golden files](chunking/strategy-versions-and-golden-files.md) |
| Where do the chunking algorithm and its splitter come from? | [Third-party notices](../../THIRD-PARTY-NOTICES.md) |

## docs/adr/README.md

The heading for this list is `## Chunking`.

- [Chunk boundaries are optimized with dynamic programming](0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [Chunking runs as a separate service](0401-chunking-runs-as-a-separate-service.md)
- [The chunking service loads no embedding model](0402-chunking-service-loads-no-embedding-model.md)
- [A large text compares only neighboring segments](0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](0407-limits-without-a-solution-group-by-size.md)
- [A token is a whitespace-separated word](0408-a-token-is-a-whitespace-separated-word.md)
- [A strategy version pins chunk boundaries](0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 words](0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 words](0411-minimum-and-segment-size-are-50-words.md)
- [The minimum chunk size is a soft limit](0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [Contradictory sizes are rejected](0413-contradictory-sizes-are-rejected.md)
- [The text of a chunk request is limited to 200,000 characters](0414-chunk-text-is-limited-to-200000-characters.md)
- [The source type selects the text preparation](0415-the-source-type-selects-the-text-preparation.md)
- [Request metadata is copied without interpretation](0416-request-metadata-is-copied-without-interpretation.md)
- [The chunk handler is synchronous](0417-the-chunk-handler-is-synchronous.md)
- [The reward cache lives for one run](0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](0419-vectors-and-matrix-are-released-early.md)
- [The embedding endpoint is a full base URL](0420-the-embedding-endpoint-is-a-full-base-url.md)
- [The embedding client opens one HTTP client per batch](0421-one-http-client-per-embedding-batch.md)
- [The chunker is a first-party implementation of a published algorithm](0422-the-chunker-is-a-first-party-implementation.md)

## docs/specification/stories.md

None: the service has no direct user.

## docs/DOCUMENTATION_GOVERNANCE.md

New row of `## Review triggers`:

| Change | Documents to update |
|---|---|
| The `POST /chunk` contract, a strategy version or a golden file | [Chunking](specification/chunking/README.md) and its topic |

New row of `## Ownership`, and the row "Status codes, error bodies and field tables of every route and tool" then says "of every route of the orchestrator and every tool":

| Kind of fact | Owning location |
|---|---|
| Status codes, error bodies and field tables of the chunking service | [Chunk request and response](specification/chunking/chunk-request-and-response.md) |
