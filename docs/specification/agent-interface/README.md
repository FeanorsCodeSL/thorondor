# Agent interface
[System specification](../README.md)

What an agent or a client can call, and what it gets back. Read this page before you change a REST route, an MCP tool, a field, an error, a request limit, health, logging or MCP conformance. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- The REST routes of the orchestrator and the MCP endpoint `/mcp`.
- The four MCP tools `web_search`, `web_fetch`, `web_map` and `web_crawl`, and the two ways to reach them over stdio.
- The field tables, limits and defaults of every request and response, the outcome codes, and every status code and error body.
- Limits for a whole request: size, admission, deadlines and cancellation.
- `/health`, the access rule, the log lines, the request ID and the MCP conformance run.

What an operation does with a request belongs to [Search](../search/README.md), [Page fetch](../page-fetch/README.md) and [Site crawl](../site-crawl/README.md). Environment variables belong to [Deployment](../deployment/README.md).

## How it behaves

- REST and MCP run the same function for search, fetch, map and crawl, and return the same body ([REST routes](rest-routes.md), [MCP tools](mcp-tools.md)). Crawl jobs exist only in REST.
- Both stdio routes forward the four tools to REST, so one process serves every agent and its limits hold for all of them together ([Stdio routes](stdio-routes.md)).
- A request is checked against its [fields and limits](request-fields.md) before any work starts.
- A request over the limit of its route waits for its turn. Work is bounded and stops when its deadline expires or its caller leaves ([Request limits](request-limits.md)).
- An operation reports how it ended with a value of a closed list ([Outcome codes](outcome-codes.md)). An operation that cannot run returns an error with a closed code ([Errors and status codes](errors-and-status-codes.md)).
- Text and values from a web page are labeled as untrusted data ([Untrusted content](untrusted-content.md)).
- `/health` says only that the process answers ([Health](health.md)).
- Nobody is authenticated; the default configuration publishes the port on the local machine only ([Access](access.md)).
- The service acts only when it is called. It has no schedules, notifications, webhooks or browser actions.

## Where to change it

| Change | Start in |
|---|---|
| A route, its statuses or the middleware | `orchestrator/app.py` |
| A request or response field, or its limit | `orchestrator/models.py`; for the entries of the list `structured`, `orchestrator/structured_models.py`; for a type that the proxy also needs, `thorondor_contracts.py` |
| An outcome code | `orchestrator/outcome_codes.py` and the `Literal` in `orchestrator/models.py` |
| A tool, its arguments or its HTTP transport | `orchestrator/mcp_server.py`, with the same signature in `thorondor_cli/mcp_proxy.py` |
| A tool description or a default of the resource policy | `thorondor_contracts.py` |
| A tool annotation or the shape of an MCP result | `thorondor_mcp.py` |
| Admission, a deadline or a byte limit | `orchestrator/resource_policy.py` |
| How long the stdio proxy waits for an answer | `thorondor_cli/mcp_proxy.py` |
| A log field, the request ID or redaction | `orchestrator/observability.py` |
| The conformance profile or its scoring | `tools/mcp-conformance/profile.json`, `orchestrator/mcp_conformance_profile.py` |
| The conformance run | `scripts/run-mcp-conformance.py`, `scripts/evaluate-mcp-conformance.py`, `scripts/mcp-conformance-server.py` |

A change to a route or a tool updates the field table, the error table and the `Surface` table below in the same change.

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [REST routes](rest-routes.md), [Errors and status codes](errors-and-status-codes.md) | `orchestrator/app.py` | `orchestrator/tests/test_app_rest.py`, `orchestrator/tests/test_crawl_job_api.py` |
| [Request fields](request-fields.md) and the response pages | `orchestrator/models.py`, `orchestrator/structured_models.py`, `thorondor_contracts.py` | `orchestrator/tests/test_models.py`, `orchestrator/tests/test_phase0_compatibility.py`, `orchestrator/tests/test_search_topics.py` |
| [Outcome codes](outcome-codes.md) | `orchestrator/outcome_codes.py`, `orchestrator/models.py` | `orchestrator/tests/test_outcome_codes.py` |
| [MCP tools](mcp-tools.md) | `orchestrator/mcp_server.py`, `thorondor_mcp.py` | `orchestrator/tests/test_mcp.py` |
| [MCP protocol](mcp-protocol.md) | `orchestrator/app.py`, `orchestrator/mcp_server.py` | `orchestrator/tests/test_mcp_wire.py` |
| [Stdio routes](stdio-routes.md) | `thorondor_cli/mcp_proxy.py`, `orchestrator/mcp_server.py` | `thorondor_cli/tests/test_mcp_proxy.py`, `thorondor_cli/tests/test_mcp_proxy_wire.py`, `orchestrator/tests/test_mcp_stdio.py` |
| [Request limits](request-limits.md) | `orchestrator/resource_policy.py`, `orchestrator/app.py` | `orchestrator/tests/test_resource_policy.py`, `orchestrator/tests/test_admission_wait.py`, `orchestrator/tests/test_app_rest.py` |
| [Health](health.md) | `orchestrator/app.py`, `semantic-chunking-service/chunking/app.py` | `orchestrator/tests/test_app_rest.py` |
| [Access](access.md) | `orchestrator/mcp_server.py`, `docker-compose.yml` | `orchestrator/tests/test_mcp.py` |
| [Untrusted content](untrusted-content.md) | `orchestrator/models.py`, `orchestrator/structured_models.py` | `orchestrator/tests/test_models.py`, `orchestrator/tests/test_structured_extraction.py` |
| [Logging and request IDs](logging-and-request-ids.md) | `orchestrator/observability.py`, `orchestrator/pipeline.py`, `orchestrator/discovery_stage.py` | `orchestrator/tests/test_observability.py`, `orchestrator/tests/test_app_rest.py`, `orchestrator/tests/test_discovery_stage.py` |
| [MCP conformance](mcp-conformance.md) | `orchestrator/mcp_conformance_profile.py`, `tools/mcp-conformance/` | `orchestrator/tests/test_mcp_conformance_profile.py` |

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| `/health` answers without settings and without another service | Call `/health` while every dependency is stopped | `test_health_is_process_only` in `orchestrator/tests/test_app_rest.py` |
| REST and MCP return the same body for the same request | Compare `structuredContent` with the REST body | `test_rest_mcp_parity_over_fake_dependency_cases`, `test_fetch_rest_and_in_process_mcp_are_equivalent` and `test_site_rest_and_in_process_mcp_are_equivalent` in `orchestrator/tests/test_mcp.py` |
| The proxy offers the same tools as the orchestrator | Compare both answers to `tools/list` | `test_proxy_tool_descriptors_match_orchestrator` in `thorondor_cli/tests/test_mcp_proxy.py`, `test_stdio_tools_are_the_tools_of_the_service` in `orchestrator/tests/test_mcp_stdio.py` |
| Every stdio session uses the one running service and starts no pipeline | Call `web_fetch` from two sessions at once; the log of the service has both calls | `test_two_agent_sessions_share_the_slots_of_the_one_service` and `test_stdio_server_starts_no_pipeline_in_a_container_with_crawl_jobs_enabled` in `orchestrator/tests/test_mcp_stdio.py` |
| A stopped service is `thorondor_unreachable`, and the session goes on when it runs again | Call a tool with `THORONDOR_BASE_URL` at a port where nothing listens | `test_stopped_service_is_unreachable_until_it_runs_again` in `orchestrator/tests/test_mcp_stdio.py` |
| The proxy still accepts an answer that arrives after the admission wait and the full route time | Delay the answer of a stubbed service | `test_relay_accepts_an_answer_after_the_admission_wait_and_the_full_route_time` in `thorondor_cli/tests/test_mcp_proxy.py` |
| A version 1 search request and response stay valid | Validate the stored contract with the current models | `test_v1_compatibility_contract_pins_the_complete_monotonic_floor` and `test_v1_request_examples_remain_valid` in `orchestrator/tests/test_phase0_compatibility.py` |
| Outcome codes are closed | Compare the enums with the expected lists | `test_outcome_codes_are_closed_machine_readable_and_have_no_aliases` in `orchestrator/tests/test_outcome_codes.py` |
| A search asks the sources of a topic only when the caller names it | Search with `topic` `code` and read `stats.engine_contributions` | `test_search_asks_the_sources_of_its_topic_beside_the_general_ones` in `orchestrator/tests/test_search_topics.py` |
| A topic that does not exist is refused before any source is asked | Send `topic` `finance`; expect `422`, and over MCP the argument error | `test_rest_refuses_a_topic_it_does_not_know` and `test_mcp_refuses_a_topic_it_does_not_know_with_its_argument_error` in `orchestrator/tests/test_search_topics.py` |
| A value outside a limit is refused before any work | Send `max_urls` `999`; expect `422` | `test_invalid_bounds_are_422_before_fanout` in `orchestrator/tests/test_app_rest.py` |
| A large body is refused before validation | Send more than `MAX_REQUEST_BODY_BYTES`; expect `413` | `test_oversized_request_body_returns_413_before_validation` in `orchestrator/tests/test_app_rest.py` |
| A request over the limit of its route waits for a slot and then runs | Fill the slots, send one more request and free a slot | `test_request_over_the_limit_waits_for_a_free_slot_and_then_runs` and `test_fifth_search_runs_after_one_of_four_running_searches_ends` in `orchestrator/tests/test_admission_wait.py` |
| A route that stays full answers `429` and `/health` still answers | Set a short `ADMISSION_WAIT_S`, fill the slots and call both | `test_capacity_returns_429_with_retry_after_and_health_remains_available` in `orchestrator/tests/test_app_rest.py` |
| An expired deadline cancels the work and frees the slot | Set a short deadline; read the active count | `test_search_route_deadline_cancels_work_and_releases_admission` in `orchestrator/tests/test_resource_policy.py` |
| A caller that leaves stops its work | Close the connection during a fetch | `test_client_disconnect_stops_underlying_operation` in `orchestrator/tests/test_app_rest.py`, `test_http_disconnect_cancels_fetch_and_releases_admission` in `orchestrator/tests/test_mcp_wire.py` |
| A failed tool call is a tool error with a structured body | Call a tool while a dependency fails | `test_controlled_mcp_failure_is_a_tool_error_with_structured_body` in `orchestrator/tests/test_mcp.py` |
| An MCP result never exceeds the response limit | Set a small limit; measure the complete result | `test_mcp_result_limit_covers_complete_result_object` in `orchestrator/tests/test_mcp.py` |
| A current MCP request without the version header is refused | Leave out `MCP-Protocol-Version`; expect `400` | `test_modern_http_errors_preserve_ids_and_status_mapping` in `orchestrator/tests/test_mcp_wire.py` |
| Web content carries the untrusted label | Read `trust` in each passage | `test_passages_are_labeled_external_untrusted` in `orchestrator/tests/test_models.py` |
| Each request to the search sources writes one line with its sources, start and duration, and without the query | Search and read the `discovery_request` lines | `test_every_request_to_a_source_writes_one_log_line` and `test_request_that_gets_no_answer_also_writes_its_log_line` in `orchestrator/tests/test_discovery_stage.py` |
| The event `search_completed` has no query text | Search for a marker and read the event | `test_search_summary_log_uses_query_hash_not_raw_query` in `orchestrator/tests/test_observability.py` |
| A response carries the caller's request ID | Send `X-Request-ID` and read it back | `test_search_returns_request_id_header` in `orchestrator/tests/test_app_rest.py` |

## Surface

No entry point authenticates its caller ([Access](access.md)); the column Authorization names what else limits a call. The status codes are in [Errors and status codes](errors-and-status-codes.md).

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `POST /v1/search` | None. Reachable at the published port | Searches the web and reads pages; updates the [state of the search sources](../search/discovery-and-engines.md#state) and stores nothing else | [`SearchResponse`](search-response.md) |
| `POST /search` | As `POST /v1/search` | As `POST /v1/search` | As `POST /v1/search` |
| `POST /v1/fetch` | None. Reachable at the published port | Reads the pages; writes the page cache when it is enabled | [`FetchResponse`](fetch-response.md) |
| `POST /v1/map` | None. Reachable at the published port | Reads robots rules, sitemaps and pages of one site; with `include_search` updates the state of the search sources; stores nothing else | [`MapResponse`](site-responses.md#mapresponse) |
| `POST /v1/crawl` | None. Reachable at the published port | As `POST /v1/map`, with the content of the pages | [`CrawlResponse`](site-responses.md#crawlresponse) |
| `POST /v1/crawl/jobs` | None. The headers `X-Thorondor-Job-Scope` and `Idempotency-Key` select a job and prove no identity | Stores a job, which the worker runs | `202` or `200` with [`CrawlJobCreateResponse`](crawl-job-responses.md#crawljobcreateresponse) |
| `GET /v1/crawl/jobs/{job_id}` | None. Needs the scope that created the job | Expires jobs that are past their retention | [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus) |
| `GET /v1/crawl/jobs/{job_id}/results` | None. Needs the scope that created the job | Expires jobs that are past their retention | [`CrawlJobResultPage`](crawl-job-responses.md#crawljobresultpage) |
| `POST /v1/crawl/jobs/{job_id}/cancel` | None. Needs the scope that created the job | Marks the job as cancelled and stops a running attempt | [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus) |
| `GET /health` | None. Reachable at the published port | None | `{"status":"ok"}` |
| `GET /openapi.json`, `GET /docs`, `GET /docs/oauth2-redirect`, `GET /redoc` | None. Reachable at the published port | None | The OpenAPI document and its HTML pages |
| `POST /mcp` | None. `Host` and `Origin` must be in the allowlists | Those of the tool that is called | JSON-RPC ([MCP protocol](mcp-protocol.md)) |
| MCP tool `web_search` | That of its transport | As `POST /v1/search` | [MCP tools](mcp-tools.md) |
| MCP tool `web_fetch` | That of its transport | As `POST /v1/fetch` | [MCP tools](mcp-tools.md) |
| MCP tool `web_map` | That of its transport | As `POST /v1/map` | [MCP tools](mcp-tools.md) |
| MCP tool `web_crawl` | That of its transport | As `POST /v1/crawl` | [MCP tools](mcp-tools.md) |
| `thorondor-mcp` | The user who starts the process; sends `THORONDOR_API_KEY` as a bearer token when it is set | REST calls to `THORONDOR_BASE_URL` | JSON-RPC over stdio ([Stdio routes](stdio-routes.md#thorondor-mcp)) |
| `main()` in `orchestrator/mcp_server.py` | Access to the orchestrator container | REST calls to the service in the same container, or to `THORONDOR_BASE_URL` when it is set | JSON-RPC over stdio ([Stdio routes](stdio-routes.md#in-the-orchestrator-container)) |
| `python scripts/run-mcp-conformance.py`, `python scripts/evaluate-mcp-conformance.py` | A developer or the CI job `mcp-conformance` | Writes the output folder; the first starts a loopback server | Exit code and `evaluation.json` ([MCP conformance](mcp-conformance.md)) |

## Architectural decisions

- [`/health` reports only its own process](../../adr/0600-health-reports-only-its-own-process.md)
- [No built-in authentication, and loopback by default](../../adr/0601-no-built-in-authentication-and-loopback-by-default.md)
- [`thorondor-mcp` is a REST proxy with shared contracts](../../adr/0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md)
- [REST and MCP run the same operation](../../adr/0603-rest-and-mcp-run-the-same-operation.md)
- [Contracts are versioned and change only by addition](../../adr/0604-contracts-are-versioned-and-change-only-by-addition.md)
- [Outcomes are closed codes](../../adr/0605-outcomes-are-closed-codes.md)
- [Request bounds live on the shared models](../../adr/0606-request-bounds-live-on-the-shared-models.md)
- [One resource policy limits every operation](../../adr/0607-one-resource-policy-limits-every-operation.md)
- [Deadlines and disconnects cancel the work](../../adr/0608-deadlines-and-disconnects-cancel-the-work.md)
- [MCP over HTTP is stateless at one path](../../adr/0609-mcp-over-http-is-stateless-at-one-path.md)
- [A current MCP request without its version header is refused](../../adr/0610-a-current-mcp-request-without-its-version-header-is-refused.md)
- [A failed tool call is a tool error with a flat body](../../adr/0611-a-failed-tool-call-is-a-tool-error-with-a-flat-body.md)
- [An oversized response is refused, not cut](../../adr/0612-an-oversized-response-is-refused-not-cut.md)
- [`/mcp` accepts only allowed Host and Origin values](../../adr/0613-mcp-accepts-only-allowed-host-and-origin-values.md)
- [The legacy MCP handshake is served](../../adr/0614-the-legacy-mcp-handshake-is-served.md)
- [Whitespace around MCP headers is ignored](../../adr/0615-whitespace-around-mcp-headers-is-ignored.md)
- [MCP cache hints are private with no lifetime](../../adr/0616-mcp-cache-hints-are-private-with-no-lifetime.md)
- [`web_fetch` is not annotated as read-only](../../adr/0617-web-fetch-is-not-annotated-as-read-only.md)
- [Prompts and resources stay empty and lists send no notification](../../adr/0618-prompts-and-resources-stay-empty-and-lists-send-no-notification.md)
- [One request ID follows a request through every service](../../adr/0620-one-request-id-follows-a-request-through-every-service.md)
- [Logs are JSON with listed fields and a hashed query](../../adr/0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)
- [Web content is labeled as untrusted](../../adr/0622-web-content-is-labeled-as-untrusted.md)
- [No schedules, notifications, webhooks or browser actions](../../adr/0623-no-schedules-notifications-webhooks-or-browser-actions.md)
- [The MCP Python SDK 2 serves the protocol](../../adr/0624-the-mcp-python-sdk-2-serves-the-protocol.md)
- [The conformance claim covers only the tool server](../../adr/0625-the-conformance-claim-covers-only-the-tool-server.md)
- [A conformance run is judged from its own manifest](../../adr/0626-a-conformance-run-is-judged-from-its-own-manifest.md)
- [An unknown conformance check fails the run](../../adr/0627-an-unknown-conformance-check-fails-the-run.md)
- [The conformance tools are pinned exactly and twice](../../adr/0628-the-conformance-tools-are-pinned-exactly-and-twice.md)
- [A fetch takes at most four URLs](../../adr/0629-a-fetch-takes-at-most-four-urls.md)
- [One process serves every agent](../../adr/0630-one-process-serves-every-agent.md)

## Topics

- [REST routes](rest-routes.md): every HTTP route, its models, and the rules for all routes and versions.
- [Request fields](request-fields.md): fields, limits and defaults of every request, and the crawl-job headers.
- [Search response](search-response.md): fields of a search result and its statistics.
- [Fetch response](fetch-response.md): fields of a page result, its cache state, change and watch.
- [Structured results](structured-results.md): fields of links, tables, JSON-LD and schema extraction.
- [Map and crawl responses](site-responses.md): fields of a site map and a crawl.
- [Crawl-job responses](crawl-job-responses.md): fields of a job and of its result pages.
- [Outcome codes](outcome-codes.md): the closed lists of codes, and how to add one.
- [Errors and status codes](errors-and-status-codes.md): every status and error body, in REST, MCP and the proxy.
- [MCP tools](mcp-tools.md): the four tools, their annotations, arguments and results.
- [MCP protocol](mcp-protocol.md): revision, headers, lifecycle and protocol errors of `/mcp`.
- [Stdio routes](stdio-routes.md): `thorondor-mcp` and the command inside the orchestrator container.
- [Request limits](request-limits.md): body and response size, slots, deadlines and cancellation.
- [Health](health.md): what `/health` reports.
- [Access](access.md): who can call the service, and the Host and Origin allowlists.
- [Untrusted content](untrusted-content.md): the label on everything that comes from a page.
- [Logging and request IDs](logging-and-request-ids.md): log format, events, and what the log can hold.
- [MCP conformance](mcp-conformance.md): the claim, the run and how it is judged.
