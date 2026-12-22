# Code findings of agent-interface

Line numbers are those of this branch, which has the code of `c831736`. "Executed" means that a script called the application with faked dependencies or, for the log lines, the real application with a stub search server. "Conformance", "Orchestrator" and "CLI" are the sections `Code that looks wrong` of `research/mcp-conformance.md`, `research/orchestrator.md` and `research/thorondor-cli.md`.

| Location | Effect | Evidence | Source |
|---|---|---|---|
| `orchestrator/clients/searxng_client.py:179`, `orchestrator/observability.py:101-111` | At `LOG_LEVEL=INFO` the `httpx` logger writes the URL of each SearXNG request, so the query text is in the log beside the event that hashes it | Executed | Orchestrator, item 1 |
| `orchestrator/pipeline.py:90`, `orchestrator/fetch_pipeline.py:50` | `RETRYABLE_FETCH_OUTCOMES` exists twice. The two sets are equal, and no test compares them, so `retryable` can come to differ between search and fetch | Read; compared by a script | new |
| `orchestrator/models.py:308` | `SearchStats.fetch_outcome_counts` allows 16 entries, while there are 17 fetch outcome codes; `SiteStats.fetch_outcomes` at `orchestrator/models.py:965` allows 17. A search reads at most 20 pages, so 17 different codes in one search are only a theoretical case | Read | new |
| `orchestrator/outcome_codes.py:25`, `orchestrator/outcome_codes.py:42`, `orchestrator/outcome_codes.py:58` | `MapOutcomeCode`, `CrawlOutcomeCode` and `CacheOutcomeCode` are used only by a test. `MapOutcomeCode` has no `no_admitted_urls`, which the response type of a map allows (`orchestrator/models.py:813`), so the enum and the wire type differ | Read | Orchestrator, item 10; the difference is new |
| `orchestrator/outcome_codes.py:1` | The docstring says "future web-intelligence stages" about codes in use | Read | Orchestrator, temporal passages |
| `orchestrator/app.py:66` | The OpenAPI document reports version `0.1.0`, the default of FastAPI, while MCP reports `THORONDOR_VERSION`, `0.0.0` (`thorondor_contracts.py:5`) | Executed | new |
| `orchestrator/app.py:194-199`, `orchestrator/app.py:237-240` | The OpenAPI document does not declare the status `499`. No caller receives it, because the connection is closed | Executed | new |
| `orchestrator/app.py:66` | `/docs`, `/redoc` and `/openapi.json` are the defaults of FastAPI. No page or test says that they are wanted | Read; the routes were listed from the application | new |
| `orchestrator/mcp_server.py:120-158` | A tool argument of the wrong type gives a text error of the SDK without `structuredContent`, while a value outside a limit gives `invalid_request` with it. A client sees two shapes for a bad argument | Executed | new |
| `orchestrator/mcp_server.py:349-355` | The in-process stdio server starts the crawl-job store and worker when `CRAWL_JOBS_ENABLED` is `true`, as a second process on the job database, and nothing stops it. The documentation supports it only with jobs disabled | Read | Conformance, item 7 |
| `thorondor_cli/mcp_proxy.py:141-146`, `thorondor_cli/mcp_proxy.py:189-194`, `thorondor_cli/mcp_proxy.py:227-232`, `thorondor_cli/mcp_proxy.py:271-276` | The timeouts of the proxy are constants, so a longer route deadline in the orchestrator does not reach a stdio client | Read | CLI, S14 |
| `scripts/run-mcp-conformance.py:15`, `scripts/run-mcp-conformance.py:88`, `scripts/run-mcp-conformance.py:131` | The runner starts `node_modules/.bin/conformance`. On Windows that name is a shell script beside a `.cmd` file, so the start may fail with an uncaught `OSError` | Inferred, not run | Conformance, item 1 |
| `scripts/run-mcp-conformance.py:165-172`, `orchestrator/mcp_conformance_profile.py:470` | A run with `--scenario` writes the claim of the full profile; only `expected_scenarios` shows the smaller scope | Read | Conformance, item 2 |
| `scripts/evaluate-mcp-conformance.py:60-66` | A malformed `checks.json` raises an uncaught `ValueError`, and the runner then stores a traceback in `evaluation.json` instead of JSON. The exit code is still not zero | Read | Conformance, item 3 |
| `orchestrator/mcp_conformance_profile.py:184-190`, `orchestrator/mcp_conformance_profile.py:500` | An informational check that fails does not block a clean run, while one with an unexplained warning does | Read | Conformance, item 4 |
| `orchestrator/mcp_conformance_profile.py:490-498` | A fixture-dependent check with the status `INFO` or `SKIPPED` is listed twice in the evaluation. Only the report is affected | Read | Conformance, item 6 |
| `scripts/mcp-conformance-server.py:31-34` | `fetch_cancelled` of the test server also becomes `true` after a normal release. No test depends on it | Read | Conformance, item 5 |

## Not confirmed

| Location | Claim of the note | Result |
|---|---|---|
| `orchestrator/observability.py:106-107` | JSON log lines may mix with the JSON-RPC frames on standard output of the in-process stdio server (Conformance, item 8) | Not reproduced: importing `orchestrator/mcp_server.py` makes the MCP SDK install a root handler on standard error, so the branch that writes to standard output is not taken |
