# Model modes
[Configurator](README.md) · [System specification](../README.md)

The mode says where the embedding model and the reranker run. This page owns the three modes, how the command recognizes the active one and what the `Mode` screen does. Read it before you change `_mode_from_env` or `build_env_values` in `thorondor_cli/state.py`, or `thorondor_cli/tui/screens/model_mode.py`.

## Modes

| Mode | Models run in | Compose profile | Extra files of the Compose command |
|---|---|---|---|
| `bundled-models` | Text Embeddings Inference containers of the stack | `bundled-models` | None |
| `llamacpp` | llama.cpp containers of the stack, from [downloaded files](model-download.md) | `llamacpp-models` | `docker-compose.llamacpp.yml`, `.env.llamacpp` |
| `byo` ("bring your own") | Servers a person already runs | None | [`docker-compose.host-endpoints.yml`](endpoints-and-host-overlay.md) when the embedding server is outside the stack |

No key stores the mode. The command reads it from `.env`, in this order:

1. `llamacpp` when `.env.llamacpp` exists and `EMBEDDING_ENDPOINT` is `http://embedding:8080`.
2. `bundled-models` when `EMBEDDING_ENDPOINT` is `http://embedding:80` and `RERANKER_ENDPOINT` is `http://reranker:80`.
3. `byo` otherwise.

A new managed project is in mode `bundled-models`, because that is what the template describes.

## What a save writes

| Mode | `EMBEDDING_ENDPOINT`, `RERANKER_ENDPOINT` | Model keys | `RERANKER_PATH` |
|---|---|---|---|
| `bundled-models` | `http://embedding:80`, `http://reranker:80` | `BAAI/bge-m3` and `BAAI/bge-reranker-v2-m3`, each with its pinned revision | `/rerank` |
| `llamacpp` | `http://embedding:8080`, `http://reranker:8080` | The two aliases in `.env.llamacpp` | `/reranking` |
| `byo` | The values given, with [the host name rewritten](endpoints-and-host-overlay.md#host-rewrite) | The values given | The value given |

Every mode keeps the API keys, the LLM settings and the address of the orchestrator.

## Mode screen

- `BYO endpoints`, `bundled-models (TEI)` and `llamacpp (GGUF)` save their mode at once and return to the dashboard. `Apply` saves `byo`. `Cancel` and `Esc` leave without saving.
- `llamacpp (GGUF)` downloads the missing model files first and saves when both are present.
- `Download models` and `Cancel download` belong to [Model download](model-download.md).

## Limits

- Choosing `byo` writes the current endpoints again. While they are the endpoints of another mode, that mode stays active. Enter another embedding address on the [`Endpoints` screen](endpoints-and-host-overlay.md) to change to `byo`.
- In mode `llamacpp`, `docker-compose.llamacpp.yml` sets both endpoints in the containers. Another `RERANKER_ENDPOINT` in `.env` neither changes the mode nor reaches the orchestrator.
- A project that combines an endpoint of the stack with an external one is in mode `byo`. No profile is active then, so a deployment starts neither model container.
- The hardware each mode needs is described in [Deployment](../deployment/README.md).

## Decision

- [The mode is read from the endpoints](../../adr/0703-read-the-mode-from-the-endpoints.md)
- [Choosing llama.cpp downloads the missing models](../../adr/0709-choosing-llamacpp-downloads-the-missing-models.md)
