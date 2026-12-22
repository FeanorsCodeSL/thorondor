# Embedding requests
[Chunking](README.md) · [System specification](../README.md)

How the service asks an embedding server for the vectors of the segments. Read it before you change `semantic-chunking-service/chunking/embedding_function.py` or connect another embedding server. The service works with every server that answers the OpenAI `/v1/embeddings` contract.

## Flow

1. `EmbeddingFunction` divides the segments into batches of `EMBEDDING_BATCH_SIZE`.
2. For each batch, one after the other, it sends `POST` with the body `{"model": EMBEDDING_MODEL, "input": [<segment>, ...]}`.
3. It adds `Authorization: Bearer <EMBEDDING_API_KEY>` when the key is not blank, and `X-Request-ID` with the [ID of the chunk request](chunk-request-and-response.md#request-id).
4. It accepts only status `200`, orders the entries of `data` by `index`, and takes the `embedding` of each.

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

## Limits

- A failed batch ends the embedding of the whole text: the service sends no retry and no later batch, and the [token fallback](fallbacks.md#grouping-by-size) makes the chunks.
- `EMBEDDING_TIMEOUT_S` applies to each network operation of each batch, not to the text as a whole.
- Every batch opens its own `httpx.Client`, so batches share no connection.
- One `EmbeddingFunction` serves all requests of the process. Keep it free of request state: do not call `set_progress_callback` while a request is handled.
- The error events of `EmbeddingFunction` name the status and the URL, and leave out the body that the embedding server returned (`test_embedding_error_log_omits_upstream_body` in `semantic-chunking-service/tests/test_embedding_function.py`). With `LOG_LEVEL` `DEBUG`, the service logs that body.

## Decision

- [The chunking service loads no embedding model](../../adr/0402-chunking-service-loads-no-embedding-model.md)
- [The embedding endpoint is a full base URL](../../adr/0420-the-embedding-endpoint-is-a-full-base-url.md)
- [The embedding client opens one HTTP client per batch](../../adr/0421-one-http-client-per-embedding-batch.md)
