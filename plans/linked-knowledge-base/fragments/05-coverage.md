# Coverage of chunking

## Legacy passages

Line numbers are those of commit `c831736`. A treatment covers only the chunking subject of a line that other capabilities share.

| Legacy passage | Treatment | Target or reason |
|---|---|---|
| `README.md:28` | moved | `docs/specification/chunking/README.md` |
| `README.md:43` | moved | `docs/specification/chunking/README.md`, `Surface` |
| `README.md:401` | linked | `docs/specification/chunking/fallbacks.md` owns the meaning of `embedding_degraded`; the statistic belongs to `agent-interface` |
| `README.md:410` | linked | `docs/specification/chunking/offsets-and-exact-mode.md` owns the offsets the service returns; evidence identity belongs to `search` |
| `README.md:596-602` | linked | `Surface` in `docs/specification/chunking/README.md`; the rule belongs to `agent-interface` |
| `README.md:606` | moved | `docs/specification/chunking/chunk-request-and-response.md` and `docs/specification/chunking/embedding-requests.md`, for the ID between the chunker and the embedding server |
| `README.md:756-763` | linked | Variables and defaults belong to `deployment`; their effect is in `docs/specification/chunking/semantic-grouping.md`, `docs/specification/chunking/fallbacks.md` and `docs/specification/chunking/strategy-versions-and-golden-files.md`. "Sent to the chunker service" is dropped: nothing sends the default version |
| `README.md:765-774` | linked | Variables and defaults belong to `deployment`; their effect is in `docs/specification/chunking/embedding-requests.md` |
| `README.md:853` | linked | The variable belongs to `deployment`; `Surface` in `docs/specification/chunking/README.md` says that the service reads no credential |
| `README.md:855` | linked | The variable belongs to `deployment`; the header is in `docs/specification/chunking/embedding-requests.md` |
| `AGENTS.md:15` | moved | `docs/specification/chunking/README.md` |
| `AGENTS.md:145` | moved | The embedding fallback is an outcome to preserve in `docs/specification/chunking/README.md`; the rule about tests belongs to `engineering` |
| `docs/architecture/overview.md:47-55` | moved | `docs/specification/chunking/README.md`, `docs/specification/chunking/offsets-and-exact-mode.md` |
| `docs/architecture/overview.md:57` | moved | `docs/specification/chunking/semantic-grouping.md`, `docs/specification/chunking/fallbacks.md`; the trigger is corrected from "unreachable" to any failed request |
| `docs/architecture/overview.md:75-77` | moved | `docs/specification/chunking/embedding-requests.md`; the bundled model servers belong to `deployment` |
| `docs/architecture/overview.md:124` | moved | `docs/specification/chunking/chunk-request-and-response.md`, `docs/specification/chunking/offsets-and-exact-mode.md`; what the orchestrator verifies and how it reacts belongs to `search` |
| `docs/architecture/overview.md:162` | moved | `docs/specification/chunking/embedding-requests.md` |
| `docs/architecture/overview.md:170` | moved | `docs/specification/chunking/strategy-versions-and-golden-files.md`, corrected: a registered version holds sizes only |
| `docs/architecture/pipeline-workflow.md:42-48` | moved | `docs/specification/chunking/semantic-grouping.md`, `docs/specification/chunking/embedding-requests.md`; the loop over pages belongs to `search` |
| `docs/architecture/pipeline-workflow.md:167-182` | moved | `docs/specification/chunking/fallbacks.md`, corrected: the count is checked first, and the neighbor comparison is not degraded; `stats.embedding_degraded` belongs to `search` |
| `docs/architecture/pipeline-workflow.md:188-193` | linked | `Surface` in `docs/specification/chunking/README.md`; the rule belongs to `agent-interface` |
| `docs/architecture/dependencies.md:20` | moved | `docs/specification/chunking/embedding-requests.md` |
| `docs/architecture/dependencies.md:63-71` | dropped | Versions are read from `semantic-chunking-service/requirements.txt`, and licenses belong to `THIRD-PARTY-NOTICES.md` |
| `docs/architecture/dependencies.md:78` | dropped | `semantic-chunking-service/requirements-dev.txt` holds the list, `pytest` and `coverage` |
| `docs/architecture/dependencies.md:105` | linked | `docs/specification/chunking/chunk-request-and-response.md` owns the fields; when the orchestrator calls belongs to `search` |
| `docs/architecture/dependencies.md:106` | moved | `docs/specification/chunking/embedding-requests.md`, corrected: a text of one segment sends no request, and `X-Request-ID` is sent too |
| `docs/architecture/deployment.md:282-283` | linked | `docs/specification/chunking/README.md` names the health check of the image; the Compose services belong to `deployment` |
| `docs/architecture/deployment.md:292-297` | linked | The rule about `/health` belongs to `agent-interface` |
| `docs/architecture/deployment.md:386-388` | linked | `docs/specification/chunking/offsets-and-exact-mode.md` owns `ORCHESTRATOR_MARKDOWN`; that both images are upgraded together belongs to `deployment` |
| `docs/architecture/deployment.md:457` | linked | `Surface` in `docs/specification/chunking/README.md` corrects the advice on `CHUNKER_API_KEY`; the checklist belongs to `deployment` |
| `docs/architecture/deployment.md:459` | linked | The size of the matrix is in `docs/specification/chunking/semantic-grouping.md`; the memory limit belongs to `deployment` |
| `docs/architecture/security.md:13` | moved | The limit on segments is in `docs/specification/chunking/fallbacks.md` and the text limit in `docs/specification/chunking/chunk-request-and-response.md`; the rest of the row belongs to other capabilities |
| `docs/architecture/security.md:95` | linked | `Surface` in `docs/specification/chunking/README.md` and `docs/specification/chunking/embedding-requests.md`; secrets belong to `deployment` |
| `docs/architecture/security.md:99` | linked | `docs/specification/chunking/embedding-requests.md` says that the chunker reads `EMBEDDING_API_KEY` at startup; rotation belongs to `deployment` |
| `docs/architecture/configuration-reference.md:128-135` | linked | Variables and defaults belong to `deployment`; their effect is in the topics named for `README.md:756-763` |
| `docs/architecture/configuration-reference.md:137-146` | linked | Variables and defaults belong to `deployment`; their effect is in `docs/specification/chunking/embedding-requests.md` |
| `docs/architecture/configuration-reference.md:233` | linked | As `README.md:853` |
| `docs/architecture/configuration-reference.md:235` | linked | As `README.md:855` |
| `docs/architecture/configuration-reference.md:293` | moved | `docs/specification/chunking/embedding-requests.md`, corrected: the query string is dropped |
| `docs/architecture/url-identity-and-outcomes.md:51` | moved | `docs/specification/chunking/offsets-and-exact-mode.md`, corrected: a failed span check falls back to approximate offsets; the sentences on `evidence_id` belong to `search` |
| `THIRD-PARTY-NOTICES.md:111-134` | linked | Stays there; `docs/specification/chunking/semantic-grouping.md` links it |
| `semantic-chunking-service/tests/golden/README.md:1-12` | moved | `docs/specification/chunking/strategy-versions-and-golden-files.md`, corrected: the command needs two variables, and the interpreter path of one machine is dropped |

## Decision candidates

In the order of the note, then the decisions found in the code.

| Candidate | Record or reason for none |
|---|---|
| Dynamic programming over a similarity matrix | `0400` |
| Separate chunking service | `0401`. The `orchestrator` note has the wider candidate "Separate services with HTTP contracts"; merge the two if `search` recorded it |
| Loads no model; calls any `/v1/embeddings` server | `0402` |
| Greedy-semantic path above `CHUNKER_MAX_SEGMENTS_DP` | `0403` |
| 25th-percentile similarity threshold | `0404`, reason not recorded |
| Embedding failure degrades to token grouping | `0405` |
| `chunk_strategy` and `embedding_degraded` markers | `0406` |
| Greedy grouping when the DP has no solution | `0407` |
| Token means word | `0408` |
| Version pinning with golden files | `0409` |
| Size values 400 / 50 / 50 | `0410` for 400; `0411` for both 50s, reason not recorded |
| Soft minimum size | `0412` |
| Inconsistent params return 400 | `0413` |
| 200,000-character cap | `0414`; the reason for the number is not recorded |
| Exact `ORCHESTRATOR_MARKDOWN` mode, fail-closed `verbatim` | None here: shared decision of ticket 02, evidence identity and exact slices |
| Request metadata is opaque passthrough | `0416` |
| Synchronous `/chunk` handler | `0417` |
| Reward cache is per DP run | `0418` |
| `/health` never contacts the embedding server | None here: shared decision of ticket 07 |
| Full base URL for `EMBEDDING_ENDPOINT` | `0420` |
| 768m container limit | None here: `docker-compose.yml` belongs to `deployment`, and the `scripts-and-deployment` note has the same candidate |
| No automatic retries | None here: the source speaks of the orchestrator, and the `orchestrator` note has the candidate; `docs/specification/chunking/embedding-requests.md` states that a batch is not retried |
| First-party code; Chroma Research credited, LangChain not vendored | `0422` |
| Every variable required, no code defaults | None here: shared decision of ticket 09 |
| No inbound authentication on the chunker | None here: shared decision of ticket 07 |
| Batch size 64, timeout 60 s, new HTTP client per batch | `0421` for the client, reason not recorded. The two defaults are in `.env.example`, which belongs to `deployment` |
| Text preparation by source type (new) | `0415` |
| Vectors and matrix released early (new) | `0419` |
