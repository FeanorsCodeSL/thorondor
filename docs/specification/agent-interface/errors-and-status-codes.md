# Errors and status codes
[Agent interface](README.md) · [System specification](../README.md)

This page owns every status code and error body of the REST routes, and the matching error of the MCP tools. An error is an operation that gave no response model. A page that failed inside a successful operation is an [outcome code](outcome-codes.md), not an error.

## Shape

- REST: `{"detail": {"reason": "<code>", ...}}`. The exceptions are the rows for `404` (no route), `405`, `410`, `422` and the unhandled `500`.
- MCP tool: the flat object `{"error": "<code>", "status_code": <number>, ...}` in a result with `isError` set to `true` ([MCP tools](mcp-tools.md#results)).

## Search, fetch, map and crawl

`route` is `search`, `fetch`, `map` or `crawl`.

| Status | REST `detail` | MCP tool error | Cause |
|---|---|---|---|
| `413` | `reason` `request_body_too_large`, `max_bytes` | `request_body_too_large`, `max_bytes` | The request exceeds `MAX_REQUEST_BODY_BYTES` |
| `422` | A list of FastAPI validation errors, each with `type`, `loc`, `msg` and `input` | `invalid_request`, without the list | A field breaks a limit of [Request fields](request-fields.md) |
| `429` | `reason` `capacity_unavailable`, `route`; header `Retry-After` in seconds | `capacity_unavailable`, `route`, `retry_after_s` | No slot of the route became free within `ADMISSION_WAIT_S` |
| `499` | `reason` `client_disconnected` | None | The caller closed the connection, so it does not receive this answer |
| `500` | `reason` `response_body_too_large` | `response_body_too_large`; with `max_bytes` when the complete MCP result is too large | The response exceeds `MAX_RESPONSE_BODY_BYTES` |
| `503`, search only | `reason` `searxng_unavailable`, `dependency` `searxng` | `searxng_unavailable`, `dependency` | Every discovery query failed |
| `503`, search only | `reason` `chunker_unavailable`, `dependency` `chunker` | `chunker_unavailable`, `dependency` | The chunking service failed for every page |
| `503`, search only | `reason` `chunker_timeout`, `dependency` `chunker` | `chunker_timeout`, `dependency` | The chunking stage reached its deadline before any page had chunks |
| `504` | `reason` `deadline_cancelled`, `route` | `deadline_cancelled`, `route` | The route deadline expired and the work was cancelled |

## Crawl jobs

`413` for a large body and `422` have the shape above. The other errors have only `reason`:

| Status | `reason` | Routes | Cause |
|---|---|---|---|
| `400` | `invalid_job_scope` | All | The scope header breaks its limits |
| `400` | `invalid_idempotency_key` | Create | The key header breaks its limits |
| `400` | `crawl_job_raw_html_disabled` | Create | `capabilities` holds `raw_html` and `CRAWL_JOB_RAW_HTML_ENABLED` is `false` |
| `400` | `invalid_cursor` | Results | The cursor is malformed, of another job, or past the last result |
| `400` | `invalid_page_limit` | Results | `max_items` or `max_bytes` exceeds the operator's maximum |
| `404` | `crawl_job_not_found` | Status, results, cancel | The identifier is malformed or unknown, or the job has another scope |
| `409` | `idempotency_conflict` | Create | The key belongs to a different request |
| `413` | `result_exceeds_page_byte_limit` | Results | One stored result is larger than `max_bytes` |
| `429` | `crawl_job_store_full`; header `Retry-After` | Create | The store holds `CRAWL_JOB_MAX_RECORDS` records |
| `429` | `crawl_job_api_capacity_unavailable`; header `Retry-After` | All | No slot of `CRAWL_JOB_MAX_INFLIGHT_REQUESTS` became free within `ADMISSION_WAIT_S` |
| `503` | `crawl_jobs_disabled` | All | `CRAWL_JOBS_ENABLED` is `false` |
| `503` | `crawl_job_worker_unavailable` | Create | The worker or its store is not healthy |

`410` answers a status, results or cancel request for an expired job. Its body is a [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus) with the state `expired`, not an object under `detail`.

A create request is checked in this order: body limit, fields, slot, jobs enabled, worker, raw HTML, scope, key.

## Errors of the framework

| Status | Body | Cause |
|---|---|---|
| `404` | `{"detail":"Not Found"}` | No route has the path |
| `405` | `{"detail":"Method Not Allowed"}` | The route has another method |
| `500` | `Internal Server Error` as plain text | An error that no handler expects |

## Errors only the stdio proxy returns

On both [stdio routes](stdio-routes.md), the proxy turns each REST error above into the MCP error of the same row. It adds these:

| MCP tool error | Cause |
|---|---|
| `response_body_too_large` with `status_code` `502` | The REST response exceeds the proxy's own `MAX_RESPONSE_BODY_BYTES` |
| `deadline_cancelled` with `status_code` `504`, `route` | The proxy's own [wait for an answer](stdio-routes.md#wait-for-an-answer) ended |
| `thorondor_unreachable` with `detail`, the class of the network error; no `status_code` | The orchestrator did not answer |
| `thorondor_invalid_json`; no `status_code` | The body of a successful response is not JSON |
| `thorondor_http_error` with the received `status_code` | The error body has no `reason` |

## Limits

- The OpenAPI document declares these statuses per route, except `499`.
- Errors on `/mcp` before a tool runs are JSON-RPC errors ([MCP protocol](mcp-protocol.md#errors)). Only the body limit answers `/mcp` with the REST shape.

## Decision

- [A failed tool call is a tool error with a flat body](../../adr/0611-a-failed-tool-call-is-a-tool-error-with-a-flat-body.md)
- [Outcomes are closed codes](../../adr/0605-outcomes-are-closed-codes.md)
