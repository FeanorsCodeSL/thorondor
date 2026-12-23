# Embedding requests
[Chunking](README.md) · [System specification](../README.md)

How the service asks an embedding server for the vectors of the segments. Read it before you change `semantic-chunking-service/chunking/embedding_function.py` or connect another embedding server. The service works with every server that answers the OpenAI `/v1/embeddings` contract.

## Flow

1. `EmbeddingFunction` divides the segments into batches of `EMBEDDING_BATCH_SIZE`.
2. For each batch, as soon as a [place](#parallel-batches) is free, it sends `POST` with the body `{"model": EMBEDDING_MODEL, "input": [<segment>, ...]}`.
3. It adds `Authorization: Bearer <EMBEDDING_API_KEY>` when the key is not blank, and `X-Request-ID` with the [ID of the chunk request](chunk-request-and-response.md#request-id).
4. When the server answers with `502`, `503` or `504`, or the connection breaks, it sends the batch [once more](#second-try).
5. It accepts only status `200`, orders the entries of `data` by `index`, and takes the `embedding` of each.
6. It joins the vectors in the order of the segments, whichever batch is answered first.

[Deployment](../deployment/README.md) holds the defaults and the validation of the `EMBEDDING_*` variables. The service reads them once, at startup.

## URL

The service derives the URL from `EMBEDDING_ENDPOINT`:

| `EMBEDDING_ENDPOINT` | Request URL |
|---|---|
| Its path ends in `/embeddings` | The endpoint as it is |
| Its path ends in `/v1` | The endpoint plus `/embeddings` |
| Any other path, or none | The endpoint plus `/v1/embeddings` |

- Scheme, host, port and path prefix are kept. An endpoint without a scheme gets `http`.
- Query string and fragment are dropped, so an endpoint that needs a query parameter does not work.
- An endpoint without a host name stops the service at startup with a `ValueError`.

`test_endpoint_url_preserves_scheme_path_and_default_port` and `test_endpoint_parsing_requires_host` in `semantic-chunking-service/tests/test_embedding_function.py` check these rules.

## Parallel batches

- `EMBEDDING_CONCURRENCY` places exist for the process. The batches of all chunk requests share them, so the number of open embedding requests does not depend on the number of chunk requests or on the thread pool of the server.
- A text waits for one place at a time, and the texts that wait are served in turn. A long text therefore does not make the others wait for all its batches.
- One `httpx.AsyncClient` sends every request and keeps its connections open for the next batch. It runs in an event loop on a thread of its own, and `EmbeddingFunction.close` ends both when the service stops.
- `EMBEDDING_TIMEOUT_S` is the time for all batches of one text, the wait for places included. No other timeout applies to a request.
- A failed batch or the end of this time cancels the open requests of that text, gives their places back and sends no further batch of it. The [token fallback](fallbacks.md#grouping-by-size) makes its chunks, and other texts are not affected.

The tests are `test_simultaneous_texts_share_the_limit_and_keep_their_order_and_request_id`, `test_all_batches_use_one_http_client`, `test_no_batch_of_a_text_is_sent_after_its_first_failed_one` and `test_text_at_its_deadline_gives_its_places_back` in `semantic-chunking-service/tests/test_embedding_function.py`, and `test_closing_the_service_closes_its_http_client` in `semantic-chunking-service/tests/test_app.py`.

## Second try

- A batch is sent a second time, at once and in the same place, after status `502`, `503` or `504` or an `httpx.TransportError`. The warning `Batch <n> is sent once more after <reason>` names the reason.
- Every other status is final, `429` included, and so is the second answer. The batch then counts as failed.
- The second try gets no time of its own: `EMBEDDING_TIMEOUT_S` covers both.

The tests are `test_batch_that_the_provider_cannot_serve_for_a_moment_is_sent_once_more`, `test_batch_whose_connection_breaks_is_sent_once_more`, `test_batch_that_fails_twice_fails_its_text`, `test_batch_that_the_provider_refuses_is_not_sent_again` and `test_second_try_of_a_batch_does_not_outlast_the_time_of_its_text` in `semantic-chunking-service/tests/test_embedding_function.py`.

## Limits

- One `EmbeddingFunction` serves all requests of the process. Keep it free of request state.
- The error events of `EmbeddingFunction` name the status and the URL, and leave out the body that the embedding server returned (`test_embedding_error_log_omits_upstream_body` in `semantic-chunking-service/tests/test_embedding_function.py`). With `LOG_LEVEL` `DEBUG`, the service logs that body.

## Decision

- [The chunking service loads no embedding model](../../adr/0402-chunking-service-loads-no-embedding-model.md)
- [The embedding endpoint is a full base URL](../../adr/0420-the-embedding-endpoint-is-a-full-base-url.md)
- [Embedding batches run in parallel over one HTTP client](../../adr/0423-embedding-batches-run-in-parallel-over-one-client.md)
- [A batch gets a second try after a momentary failure](../../adr/0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)
