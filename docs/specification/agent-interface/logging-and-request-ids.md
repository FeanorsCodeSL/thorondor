# Logging and request IDs
[Agent interface](README.md) · [System specification](../README.md)

This page owns the log lines of the orchestrator and the request ID that joins them. Both are in `orchestrator/observability.py`. The chunking service writes its own lines ([Chunking](../chunking/README.md)).

## Request ID

1. The middleware takes a non-empty `X-Request-ID` header from the caller, or generates 32 hexadecimal characters.
2. The ID is on every log line written during the request, as `request_id`.
3. The clients forward it as `X-Request-ID` to SearXNG, Crawl4AI, the chunking service, the reranker, the query planner and the structured extractor. The chunking service forwards it to the embedding endpoint.
4. The response carries it as `X-Request-ID`. An unhandled error leaves the middleware before this step, so that `500` has no such header.

REST and `/mcp` work the same way. A tool call of a [stdio session](stdio-routes.md) reaches the orchestrator as a REST request, so its lines are in the log of the orchestrator with a generated ID. The session itself writes to the standard error of its own command, which the agent client reads. The crawl-job worker has no HTTP request, so its lines have no `request_id`.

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
| `sub_query_count`, `sub_queries_failed` | Queries sent to discovery, and those that failed |
| `urls_discovered`, `urls_selected`, `urls_crawled_ok`, `urls_crawled_failed` | The counters of [`SearchStats`](search-response.md#searchstats) |
| `reranked`, `evidence_quality_chunks_dropped`, `evidence_items_omitted`, `raw_markdown_omitted` | The same |
| `reason` | The [search reason](outcome-codes.md#search-reasons), the `503` reason, or `null` |
| `elapsed_ms` | Duration |

Fetch, map and crawl write no event of their own.

## Other lines of the orchestrator

| Logger | Level | When |
|---|---|---|
| `orchestrator.clients.crawl4ai_client` | `WARNING` | A page, or the answer of its [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses), is dropped because the final URL is not allowed; with the URL that was sent |
| `orchestrator.clients.crawl4ai_client` | `ERROR` | Processing a crawled page failed; with the source URL and the exception |
| `orchestrator.crawl_jobs` | `ERROR` | The worker, its store or a job failed; with the job identifier when a job is concerned |
| `orchestrator.page_cache` | `ERROR` | A background refresh failed |

`redact_url` removes the user information, the query and the fragment from the URLs in these lines.

## What the log can hold

- The orchestrator's own events hold no query text and no page text.
- The `httpx` logger writes the URL of each request at `INFO`. The URL of a SearXNG request holds the query, so at `LOG_LEVEL=INFO` the query text is in the log. Set `LOG_LEVEL=WARNING` to leave out both these lines and `search_completed`.

## Adding an event field

1. Pass it in `extra` at the log call.
2. Add its name to the list in `JsonFormatter.format`.
3. Hash or redact a value that comes from a caller or a page.

## Decision

- [One request ID follows a request through every service](../../adr/0620-one-request-id-follows-a-request-through-every-service.md)
- [Logs are JSON with listed fields and a hashed query](../../adr/0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)
