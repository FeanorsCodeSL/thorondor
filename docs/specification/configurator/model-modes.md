# Model modes
[Configurator](README.md) · [System specification](../README.md)

The mode says where the embedding model and the reranker run. This page owns the two modes, how the command recognizes the active one and what the `Mode` screen does. Read it before you change `_mode_from_env` or `build_env_values` in `thorondor_cli/state.py`, or `thorondor_cli/tui/screens/model_mode.py`.

## Modes

| Mode | Models run in | Compose profile | Extra files of the Compose command |
|---|---|---|---|
| `llamacpp` | llama.cpp containers of the stack, from [downloaded files](model-download.md) | `llamacpp-models` | `docker-compose.llamacpp.yml`, `.env.llamacpp` |
| `byo` ("bring your own") | Servers a person already runs | None | [`docker-compose.host-endpoints.yml`](endpoints-and-host-overlay.md) when an endpoint resolves to `host.docker.internal` |

No key stores the mode. The command reads it from `.env`, in this order:

1. `llamacpp` when `.env.llamacpp` exists and `EMBEDDING_ENDPOINT` is `http://embedding:8080`.
2. `byo` otherwise.

A new managed project is in mode `llamacpp`, because `.env.llamacpp` is created alongside `.env` whose template sets `EMBEDDING_ENDPOINT=http://embedding:8080`.

## What a save writes

| Mode | `EMBEDDING_ENDPOINT`, `RERANKER_ENDPOINT` | Model keys | `RERANKER_PATH` |
|---|---|---|---|
| `llamacpp` | `http://embedding:8080`, `http://reranker:8080` | The two aliases in `.env.llamacpp` | `/reranking` |
| `byo` | The values given, with [the host name rewritten](endpoints-and-host-overlay.md#host-rewrite) | The values given | The value given |

Every mode keeps the API keys and the address of the orchestrator.

## Mode screen

- `BYO endpoints` and `llamacpp (GGUF)` save their mode at once and return to the dashboard. `Apply` saves `byo`. `Cancel` and `Esc` leave without saving.
- `llamacpp (GGUF)` downloads the missing model files first and saves when both are present.
- `Download models` and `Cancel download` belong to [Model download](model-download.md).

## Limits

- Choosing `byo` writes the current endpoints again. While they remain the `llamacpp` endpoints alongside `.env.llamacpp`, `llamacpp` stays active. Enter another embedding address on the [`Endpoints` screen](endpoints-and-host-overlay.md) to change to `byo`.
- In mode `llamacpp`, `docker-compose.llamacpp.yml` sets both endpoints in the containers. Another `RERANKER_ENDPOINT` in `.env` neither changes the mode nor reaches the orchestrator.
- A project that points `EMBEDDING_ENDPOINT` outside `http://embedding:8080` is in mode `byo`. No profile is active then, so a deployment starts neither model container.
- The hardware each mode needs is described in [Deployment](../deployment/README.md).

## Decision

- [The mode is read from the endpoints](../../adr/0703-read-the-mode-from-the-endpoints.md)
- [Choosing llama.cpp downloads the missing models](../../adr/0709-choosing-llamacpp-downloads-the-missing-models.md)
- [llama.cpp is the sole bundled model profile](../../adr/0818-llamacpp-is-the-sole-bundled-model-profile.md)
