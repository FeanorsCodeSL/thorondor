# Endpoints and host overlay
[Configurator](README.md) · [System specification](../README.md)

This page owns how a person's own model servers are configured: the `Endpoints` screen, the connection test, the rewrite of `localhost` and the generated Compose overlay. Read it before you change `thorondor_cli/tui/screens/endpoint_form.py`, `thorondor_cli/probe.py` or the overlay functions of `thorondor_cli/state.py`.

## Endpoints screen

The form edits `EMBEDDING_ENDPOINT`, `EMBEDDING_MODEL`, `EMBEDDING_API_KEY`, `RERANKER_ENDPOINT`, `RERANKER_MODEL`, `RERANKER_PATH`, `RERANKER_API_KEY`, `LLM_ENDPOINT`, `LLM_MODEL` and `LLM_API_KEY`. The three API keys are masked. `Save` writes them as mode `byo`, with `/rerank` for a blank path, through the [save flow](settings-files.md#flow).

## Connection test

`Test connection` sends one real request to each server, from the host and with the typed values:

| Server | Request |
|---|---|
| Embedding | `POST <base URL>/v1/embeddings` with the model and the input `ping` |
| Reranker | `POST <base URL><rerank path>` with the model, the query `ping` and one document |

The screen then shows the rewritten addresses and one result for each server:

| Result | Meaning |
|---|---|
| `ok` | A `2xx` answer |
| `auth_error` | `401` or `403` |
| `model_not_found` | `404`, or `400` with the word `model` in the first 240 characters of the answer |
| `unreachable` | No connection, or no answer within 30 seconds |
| `other` | Any other status |

The API key is sent as a bearer token and is not part of a result. The LLM endpoint is not tested.

## Host rewrite

Inside a container `localhost` is the container itself. A save in mode `byo` replaces the host `localhost` or `127.0.0.1` of the embedding and the reranker endpoint with `host.docker.internal`, and keeps the scheme, port, path and query. `LLM_ENDPOINT` is stored as typed.

## Host overlay

The base Compose file attaches the chunker, which calls the embedding server, only to the `internal` network. In mode `byo`, when `EMBEDDING_ENDPOINT` has a host other than `embedding`:

1. A save writes `docker-compose.host-endpoints.yml` into the project folder. It attaches the chunker to `internal` and `egress`.
2. When the embedding or the reranker endpoint names `host.docker.internal`, the overlay also maps that name to `host-gateway` for the chunker and the orchestrator.
3. A [deployment](stack-deployment.md) adds the overlay to its Compose files. It fails when the file is missing.

The orchestrator, which calls the reranker, is attached to `egress` in the base file. The networks are described in [URL safety](../url-safety/README.md).

## Limits

- The test sends the embedding request to `/v1/embeddings` below the typed address, so it fails for an address that already ends in `/v1`.
- The test blocks the screen until both servers answer.
- A return to another mode leaves the overlay file in the folder. Deployments in that mode ignore it.
- Entering the endpoints of the stack selects the [mode](model-modes.md) they belong to.

## Decision

- [A generated overlay gives the chunker egress only for an external embedding server](../../adr/0702-generated-overlay-for-external-embedding-servers.md)
- [The connection test sends real model requests](../../adr/0707-connection-test-sends-real-model-requests.md)
