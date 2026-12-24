# Embedding requests
[Chunking](README.md) · [System specification](../README.md)

How `EmbeddingClient` asks an embedding server for the vectors of the segments. Read it before you change `orchestrator/chunking/embedding_client.py` or connect another embedding server. The client works with every server that answers the OpenAI `/v1/embeddings` contract.

## Flow

1. `EmbeddingClient.embed_array` (and `embed`, which converts the array to nested Python lists for callers needing plain lists) divides the segments into batches of `EMBEDDING_BATCH_SIZE`.
2. For each batch, as soon as a [place](#parallel-batches) is free, it sends `POST` with the body `{"model": EMBEDDING_MODEL, "input": [<segment>, ...]}`.
3. It adds `Authorization: Bearer <EMBEDDING_API_KEY>` when the key is not blank, and `X-Request-ID` from `orchestrator/observability.py` ([Logging and request IDs](../agent-interface/logging-and-request-ids.md#request-id)).
4. When the server answers with `502`, `503` or `504`, or an `httpx.TransportError` occurs, it sends the batch [once more](#second-try).
5. It accepts only status `200`, orders the entries of `data` by `index`, and converts each batch immediately into a `float32` NumPy array so raw JSON float lists are discarded before stacking.
6. It stacks the batch arrays in the order of the segments, whichever batch is answered first.

[Deployment](../deployment/README.md) holds the defaults and validation of the `EMBEDDING_*` variables in `orchestrator/settings.py`.

## URL

The client derives the URL from `EMBEDDING_ENDPOINT`:

| `EMBEDDING_ENDPOINT` | Request URL |
|---|---|
| Its path ends in `/embeddings` | The endpoint as it is |
| Its path ends in `/v1` | The endpoint plus `/embeddings` |
| Any other path, or none | The endpoint plus `/v1/embeddings` |

- Scheme, host, port and path prefix are kept. An endpoint without a scheme gets `http`.
- Query string and fragment are dropped, so an endpoint that needs a query parameter does not work.
- An endpoint without a host name raises `ValueError` during initialization.

`test_endpoint_url_preserves_scheme_path_and_default_port` and `test_endpoint_parsing_requires_host` in `orchestrator/tests/test_embedding_client.py` check these rules.

## Parallel batches

- `EMBEDDING_CONCURRENCY` places exist for the orchestrator process in one `asyncio.Semaphore`. The batches of all concurrent pages share them.
- A text acquires one place at a time on the orchestrator's `asyncio` event loop without spawning any background thread or secondary event loop.
- One `httpx.AsyncClient` sends every request and reuses connections across batches and searches. `PipelineDeps.aclose` closes it through `InProcessSemanticChunker.aclose`.
- `EMBEDDING_TIMEOUT_S` is the deadline for all batches of one text, including waiting for places. No separate per-request timeout overrides it.
- A failed batch or `EMBEDDING_TIMEOUT_S` expiry cancels open requests of that text, releases their places and sends no further batch of it. The [token fallback](fallbacks.md#grouping-by-size) makes its chunks, and other pages are not affected. External cancellation (`asyncio.CancelledError`) propagates without falling back.

The tests are `test_simultaneous_texts_share_the_limit_and_keep_their_order_and_request_id`, `test_all_batches_reuse_one_owned_http_client_and_aclose_closes_it`, `test_no_batch_of_a_text_is_sent_after_its_first_failed_one`, `test_text_at_its_deadline_gives_its_places_back` and `test_embedding_client_spawns_no_background_thread` in `orchestrator/tests/test_embedding_client.py`.

## Second try

- A batch is sent a second time, at once and in the same place, after status `502`, `503` or `504` or an `httpx.TransportError`. The warning `Batch <n> is sent once more after <reason>` names the reason.
- Every other status is final, `429` included, and so is the second answer. The batch then counts as failed.
- The second try gets no time of its own: `EMBEDDING_TIMEOUT_S` covers both.

The tests are `test_batch_that_the_provider_cannot_serve_for_a_moment_is_sent_once_more`, `test_batch_whose_connection_breaks_is_sent_once_more`, `test_batch_that_fails_twice_fails_its_text`, `test_batch_that_the_provider_refuses_is_not_sent_again` and `test_second_try_of_a_batch_does_not_outlast_the_time_of_its_text` in `orchestrator/tests/test_embedding_client.py`.

## Limits

- One `EmbeddingClient` serves all searches of the orchestrator process and holds no per-request state.
- Error log lines name the status and the redacted URL (`redact_url` removes credentials, query and fragment) and omit the upstream response body (`test_embedding_error_log_omits_upstream_body_and_redacts_credentials` in `orchestrator/tests/test_embedding_client.py`). With `LOG_LEVEL=DEBUG`, the client logs that body.

## Decision

- [Chunking loads no embedding model](../../adr/0402-chunking-service-loads-no-embedding-model.md)
- [The embedding endpoint is a full base URL](../../adr/0420-the-embedding-endpoint-is-a-full-base-url.md)
- [A batch gets a second try after a momentary failure](../../adr/0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)
- [Chunking runs in-process asynchronously with bounded DP memory](../../adr/0425-chunking-runs-in-process-asynchronously.md)
