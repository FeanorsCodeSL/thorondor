# Logging and request IDs
[Agent interface](README.md) · [System specification](../README.md)

This page owns the log lines of the orchestrator and the request ID that joins them. Both are in `orchestrator/observability.py`. The chunking service writes its own lines ([Chunking](../chunking/README.md)).

## Request ID

1. The middleware takes a non-empty `X-Request-ID` header from the caller, or generates 32 hexadecimal characters.
2. The ID is on every log line written during the request, as `request_id`.
3. The clients forward it as `X-Request-ID` to SearXNG, Crawl4AI, the chunking service and the reranker. The chunking service forwards it to the embedding endpoint.
4. The response carries it as `X-Request-ID`. An unhandled error leaves the middleware before this step, so that `500` has no such header.

REST and `/mcp` work the same way. A tool call of a [stdio session](stdio-routes.md) reaches the orchestrator as a REST request, so its lines are in the log of the orchestrator with a generated ID. The session itself writes to the standard error of its own command, which the agent client reads.

## Format

A line is one JSON object with `level`, `logger` and `message`, then `request_id` when there is one, then the event fields below, and `exc_info` with an exception. `JsonFormatter` copies only the listed event fields; another `extra` field does not reach the log.

`LOG_LEVEL` sets the level of the root logger. The format applies from the moment the settings load to every logger that reaches the root, libraries included. The start-up and access lines of Uvicorn keep their own plain format; an access line holds the path with its query string.

The lines go to the handler that the root logger already has. Importing `orchestrator/mcp_server.py` creates one through the MCP SDK, on standard error. Without a handler, `configure_json_logging` adds one on standard output.

## Event `search_completed`

One line at `INFO` per search that ends with a response or with a `503`. A search that ends at the route deadline or without a slot writes none.

| Field | Meaning |
|---|---|
| `event` | `search_completed` |
| `query_hash` | First 16 hexadecimal characters of the SHA-256 of the query |
| `sub_query_count`, `sub_queries_failed` | Sub-queries of the search, and the entries of `subquery_diagnostics` that failed |
| `urls_discovered`, `urls_selected`, `urls_crawled_ok`, `urls_crawled_failed` | The counters of [`SearchStats`](search-response.md#searchstats) |
| `reranked`, `evidence_quality_chunks_dropped`, `evidence_items_omitted`, `raw_markdown_omitted` | The same |
| `reason` | The [search reason](outcome-codes.md#search-reasons), the `503` reason, or `null` |
| `elapsed_ms` | Duration |

Fetch, map and crawl write no event of their own.

## Event `discovery_request`

One line at `INFO` per request to the [search sources](../search/discovery-and-engines.md#sources), also when no answer arrives. The search of a site map writes it too.

| Field | Meaning |
|---|---|
| `event` | `discovery_request` |
| `sources` | Names of the sources that the request asks |
| `started_at` | Start of the request, in seconds since 1970-01-01 UTC |
| `query_hash` | As in `search_completed`, of the query that was sent |
| `elapsed_ms` | Duration, without the wait for a free source |

`started_at` plus `elapsed_ms` is the end of the request, from which the pause of each source runs.

## Event `discovery_source_missing`

One line at `WARNING` when the `/config` of SearXNG does not list a source that would be asked. Each name is reported once per process, in `sources`.

## Event `reranker_batch_failed`

One line at `WARNING` from `orchestrator.clients.reranker_client` whenever a reranker batch times out, fails over HTTP, returns invalid JSON or contains a missing or invalid score. External caller cancellation propagates without writing this event.

| Field | Meaning |
|---|---|
| `event` | `reranker_batch_failed` |
| `batch_index` | Zero-based index of the batch within the rerank call |
| `reason` | Short failure category: `timeout`, `status_<code>`, `transport_error`, `http_error`, `invalid_json`, `malformed_response`, `empty_results`, `malformed_item`, `missing_score`, `invalid_score`, `invalid_index` or `no_usable_results` |

The line holds no query text and no chunk text.

## Other lines of the orchestrator

| Logger | Level | When |
|---|---|---|
| `orchestrator.clients.crawl4ai_client` | `WARNING` | A page, or the answer of its [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses), is dropped because the final URL is not allowed; with the URL that was sent |
| `orchestrator.clients.crawl4ai_client` | `ERROR` | Processing a crawled page failed; with the source URL and the exception |
| `orchestrator.source_schedule` | `WARNING` | The state of the search sources is unreadable and starts empty, or cannot be written and is kept in memory |

`redact_url` removes the user information, the query and the fragment from the URLs in these lines.

## What the log can hold

- The orchestrator's own events hold no query text and no page text.
- The `httpx` logger writes the URL of each request at `INFO`. The URL of a SearXNG request holds the query, so at `LOG_LEVEL=INFO` the query text is in the log. Set `LOG_LEVEL=WARNING` to leave out these lines, `search_completed` and `discovery_request`.
- The log of the Crawl4AI container names each address it opens. The address that the [browser backup](../search/browser-backup.md) opens holds the query.

## Adding an event field

1. Pass it in `extra` at the log call.
2. Add its name to the list in `JsonFormatter.format`.
3. Hash or redact a value that comes from a caller or a page.

## Decision

- [One request ID follows a request through every service](../../adr/0620-one-request-id-follows-a-request-through-every-service.md)
- [Logs are JSON with listed fields and a hashed query](../../adr/0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)
