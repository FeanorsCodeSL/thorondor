# REST routes
[Agent interface](README.md) · [System specification](../README.md)

This page owns the list of HTTP routes of the orchestrator, the model each route takes and returns, and the rules that hold for every route. `orchestrator/app.py` defines the routes on one FastAPI application. The fields of each model are on the pages the table links; the status codes and their bodies are in [Errors and status codes](errors-and-status-codes.md).

| Route | Request | Success |
|---|---|---|
| `POST /v1/search` | [`SearchRequest`](request-fields.md#searchrequest) | `200` [`SearchResponse`](search-response.md#searchresponse) |
| `POST /search` | The same handler as `POST /v1/search` | The same response |
| `POST /v1/fetch` | [`FetchRequest`](request-fields.md#fetchrequest) | `200` [`FetchResponse`](fetch-response.md#fetchresponse) |
| `POST /v1/map` | [`MapRequest`](request-fields.md#maprequest) | `200` [`MapResponse`](site-responses.md#mapresponse) |
| `POST /v1/crawl` | [`CrawlRequest`](request-fields.md#crawlrequest) | `200` [`CrawlResponse`](site-responses.md#crawlresponse) |
| `POST /v1/crawl/jobs` | [`CrawlRequest`](request-fields.md#crawlrequest) and the [job headers](request-fields.md#crawl-job-headers) | `202` for a new job and `200` for a replay, both [`CrawlJobCreateResponse`](crawl-job-responses.md#crawljobcreateresponse) |
| `GET /v1/crawl/jobs/{job_id}` | The job scope header | `200` [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus) |
| `GET /v1/crawl/jobs/{job_id}/results` | The job scope header and the [page parameters](request-fields.md#crawl-job-result-parameters) | `200` [`CrawlJobResultPage`](crawl-job-responses.md#crawljobresultpage) |
| `POST /v1/crawl/jobs/{job_id}/cancel` | The job scope header, no body | `200` [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus) |
| `GET /health` | None | `200` `{"status":"ok"}` ([Health](health.md)) |
| `GET /openapi.json` | None | `200`, the OpenAPI document of the routes above |
| `GET /docs`, `GET /docs/oauth2-redirect`, `GET /redoc` | None | `200`, the HTML pages that FastAPI serves for that document |
| `POST /mcp` | A JSON-RPC request | The MCP endpoint ([MCP protocol](mcp-protocol.md)) |

## Rules

- A path matches exactly: the application has `redirect_slashes=False`, so `/v1/search/` is `404`. Only the MCP endpoint answers with and without a final slash.
- A body is a JSON object sent as `Content-Type: application/json`.
- An unknown field in a body is ignored. A `null` for a field whose type does not list `null` is `422`.
- A response carries every field of its model. A field without a value holds its default: `null`, `0`, `false`, an empty list or an empty object.
- Search, fetch, map and crawl run the same function as their MCP tool, so both return the same body ([MCP tools](mcp-tools.md)). The crawl-job routes have no MCP tool.
- Every response that a route returns carries `X-Request-ID` ([Logging and request IDs](logging-and-request-ids.md)).
- In the OpenAPI document, each request model of search, fetch, map and crawl has the extension `x-resource-policy`, which says that server limits apply. [Request limits](request-limits.md) describes them.

## Versions

- The path prefix `/v1` and the field `schema_version` name the version of a contract. `/search` is an alias without a version.
- A change to a version 1 contract only adds: a new optional field or a new enum value. `orchestrator/tests/test_phase0_compatibility.py` holds the smallest `thorondor.search.v1` contract that must stay valid.

## Limits

- No route creates a schedule, sends a notification or a webhook, or performs a browser action.
- No route authenticates its caller ([Access](access.md)).

## Decision

- [Contracts are versioned and change only by addition](../../adr/0604-contracts-are-versioned-and-change-only-by-addition.md)
- [No schedules, notifications, webhooks or browser actions](../../adr/0623-no-schedules-notifications-webhooks-or-browser-actions.md)
