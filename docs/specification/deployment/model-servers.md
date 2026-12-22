# Model servers
[Deployment](README.md) · [System specification](../README.md)

Where the embedding model, the reranker and the optional chat model run, and what a server must speak. Read this page before you point Thorondor at your own server or change a model profile. No first-party image contains a model: each model is an HTTP endpoint that the operator configures.

## Endpoint contracts

| Role | Caller | Request | Answer the caller reads |
|---|---|---|---|
| Embedding | Chunking service | `POST` with `model` and `input`, a list of texts | `data`, a list of items with `index` and `embedding` |
| Reranker | Orchestrator | `POST <RERANKER_ENDPOINT><RERANKER_PATH>` with `query`, `documents` and `model` | An object with `results` or `data`, a list of items with `index` and `score`, `relevance_score` or `rank_score` |
| Chat, optional | Orchestrator | `POST <LLM_ENDPOINT>/v1/chat/completions` | OpenAI chat completion |

- The embedding URL is `EMBEDDING_ENDPOINT` when its path ends in `/embeddings`, `EMBEDDING_ENDPOINT` plus `/embeddings` when it ends in `/v1`, and `EMBEDDING_ENDPOINT` plus `/v1/embeddings` otherwise.
- `LLM_ENDPOINT` is the address without `/v1`.
- Each API key that is set is sent as `Authorization: Bearer`.
- When the embedding server fails, [chunking](../chunking/README.md) uses its fallback and a search answers with `stats.embedding_degraded` `true`. When the reranker fails, a [search](../search/README.md) answers with `stats.reranked` `false`.

## Your own endpoints

1. Set `EMBEDDING_ENDPOINT`, `EMBEDDING_MODEL`, `RERANKER_ENDPOINT`, `RERANKER_MODEL` and `RERANKER_PATH` in `.env`, and the API keys the servers ask for.
2. Start the base stack without a profile: `scripts/deploy.ps1 -Profile ""`, or `docker compose up -d`. The Bash scripts always select a profile.
3. Give the chunking service a route to an embedding server outside the stack. In the base stack it has no access to other networks ([URL safety](../url-safety/README.md)), so it needs a Compose file that adds `egress` to its networks. The [configurator](../configurator/README.md) writes such a file, `docker-compose.host-endpoints.yml`. The orchestrator, which calls the reranker and the chat model, already has that route.

`localhost` in an endpoint means the container itself. A server on the Docker host is reachable from a container at `host.docker.internal`, which Docker on Linux resolves only when the service maps that name to `host-gateway`.

## Bundled Text Embeddings Inference

The profile `bundled-models` of `docker-compose.yml` starts two Text Embeddings Inference (TEI) servers, `embedding` and `reranker`, that download `EMBEDDING_MODEL` and `RERANKER_MODEL` at the pinned revisions from Hugging Face on every start of a new container, because no volume keeps the files. The image runs on `linux/amd64` only and is built for CUDA.

Two settings of the template do not match the pinned server ([upstream components](upstream-components.md#text-embeddings-inference)):

- Its `/rerank` route requires the field `texts` and answers with a list, while the orchestrator sends `documents` and reads an object. Every rerank request fails, and searches answer with `stats.reranked` `false`.
- It accepts at most 32 texts in one request, while `EMBEDDING_BATCH_SIZE` is `64`. A text of more than 32 segments falls back, unless `EMBEDDING_BATCH_SIZE` is 32 or less.

## llama.cpp servers

The profile `llamacpp-models` of `docker-compose.llamacpp.yml` starts the same two services with `LLAMACPP_IMAGE`. The image has no GPU build, and it runs on `linux/amd64` and `linux/arm64`.

Before the first start, both model files must be in `models/`, under the names that `LLAMACPP_EMBEDDING_MODEL` and `LLAMACPP_RERANKER_MODEL` give after `/models/`. `thorondor --project-dir . download-models` downloads the two files of the template and checks their SHA-256. Another GGUF file works when you place it there and change the variable.

The overlay sets the endpoints, the model names and the rerank path `/reranking` itself. The orchestrator and the chunking service see the names in `LLAMACPP_RERANKER_ALIAS` and `LLAMACPP_EMBEDDING_ALIAS`. The servers do not receive these names.

## Licenses

A model or a model server has its own license, and a license can change between releases. Check the license of the exact version before you add it to a stack, a template or an image, and record it in [upstream components](upstream-components.md) and in [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md). The repository contains no model file, and `.gitignore` excludes `models/`.

## Decision

- [Model servers are operator endpoints with optional profiles](../../adr/0803-operator-model-endpoints.md)
- [llama.cpp servers are an alternative to the bundled servers](../../adr/0804-llamacpp-profile.md)
- [llama.cpp context, batch and pooling values](../../adr/0810-llamacpp-server-values.md)
