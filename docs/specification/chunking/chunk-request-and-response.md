# Chunk request and response
[Chunking](README.md) · [System specification](../README.md)

The contract of `POST /chunk`: its fields, its checks, its status codes and its error bodies. Read it before you call the service or change `semantic-chunking-service/chunking/models.py` or `semantic-chunking-service/chunking/app.py`.

## Flow

1. The request body is validated against `ChunkRequest`. A body that fails returns `422`.
2. `resolve_strategy` finds the sizes of `strategy_version`, replaces the ones that `params` gives, and checks the result. A failure returns `400`.
3. The text is prepared as [its source type](offsets-and-exact-mode.md) says.
4. The chunks are made by [semantic grouping](semantic-grouping.md) or by [a fallback](fallbacks.md).
5. `metadata` is copied to every chunk, and the response returns `200`.

## Request

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text` | string | Required | 1 to 200,000 characters (`MAX_CHUNK_TEXT_CHARS`), counted before the preparation |
| `source_type` | `DOCUMENT`, `WEB_MARKDOWN` or `ORCHESTRATOR_MARKDOWN` | `DOCUMENT` | Selects the text preparation and the kind of offsets |
| `strategy_version` | string | The value of `CHUNKER_DEFAULT_STRATEGY_VERSION` | A [registered version](strategy-versions-and-golden-files.md) |
| `params` | object | The sizes of the version | Optional integers `max_chunk_tokens`, `min_chunk_tokens` and `initial_segment_tokens`, each replacing one size |
| `metadata` | object | `{}` | Copied to every chunk; the service does not interpret it |

An unknown field is ignored. A token is a [whitespace-separated word](semantic-grouping.md#limits).

`resolve_strategy` makes two size checks, in this order, after `params` replaced the sizes of the version:

1. `initial_segment_tokens` must not exceed `max_chunk_tokens`.
2. `min_chunk_tokens` must not exceed `max_chunk_tokens`.

A request that lowers only `max_chunk_tokens` below the segment size of the version therefore returns `400`; lower `initial_segment_tokens` and `min_chunk_tokens` with it.

## Response

| Field | Meaning |
|---|---|
| `chunks` | The chunks in text order; empty when the text holds only whitespace |
| `strategy_version` | The version that was applied |
| `chunk_count` | The length of `chunks` |
| `chunk_strategy` | The [path](fallbacks.md) that made the chunks; the strategy version when `chunks` is empty |
| `embedding_degraded` | `true` when the embedding request failed |

Each chunk holds:

| Field | Meaning |
|---|---|
| `text` | The text of the chunk |
| `token_count` | Its size in tokens |
| `position` | Its index in `chunks`, from `0` |
| `start_index`, `end_index`, `verbatim` | Its [offsets](offsets-and-exact-mode.md), and whether they are exact |
| `metadata` | The request metadata plus `strategy_version`, `chunk_strategy` and `embedding_degraded`, which replace a request key of the same name |

## Status codes and error bodies

| Status | When | Body |
|---|---|---|
| `200` | The text was chunked, by any path | The response above |
| `400` | The strategy version is not registered, or a size check failed | `{"detail": "<message>"}` |
| `422` | The body is not JSON, `text` is missing, empty or too long, or a field has the wrong type or value | `{"detail": [{"type", "loc", "msg", "input"}]}`, one entry per error, some with `ctx`. `input` repeats the rejected value, a too long `text` included |
| `500` | An exception the service does not handle, such as [vectors of different lengths](fallbacks.md#limits) | The plain text `Internal Server Error` |

These bodies are the defaults of FastAPI. They do not follow the error shape of the orchestrator, which [Agent interface](../agent-interface/README.md) owns. [Search](../search/README.md) says what the orchestrator does with each status.

## Request ID

The service takes the request ID from the `X-Request-ID` header, or creates one, and returns it in the same header on every response except `500`. It sends the ID to the [embedding server](embedding-requests.md). `test_request_id_header_is_echoed` in `semantic-chunking-service/tests/test_app.py` checks the echo.

## Limits

- One request holds one text. The service has no batch route.
- The handler is synchronous and runs in the thread pool of FastAPI, so it does not block the event loop of the server. The embedding requests run in [an event loop of their own](embedding-requests.md#parallel-batches).

## Decision

- [Contradictory sizes are rejected](../../adr/0413-contradictory-sizes-are-rejected.md)
- [The text of a chunk request is limited to 200,000 characters](../../adr/0414-chunk-text-is-limited-to-200000-characters.md)
- [Request metadata is copied without interpretation](../../adr/0416-request-metadata-is-copied-without-interpretation.md)
- [The chunk handler is synchronous](../../adr/0417-the-chunk-handler-is-synchronous.md)
