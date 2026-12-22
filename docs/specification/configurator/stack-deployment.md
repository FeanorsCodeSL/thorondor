# Deployment from the dashboard
[Configurator](README.md) · [System specification](../README.md)

This page owns what the `Deploy` screen runs, what it waits for and when it reports a failure. Read it before you change `thorondor_cli/deploy.py` or `thorondor_cli/tui/screens/deploy.py`. The deploy scripts for a checkout are a separate route, described in [Deployment](../deployment/README.md).

## Compose command

Every step runs in the project folder and starts with the arguments of the [mode](model-modes.md), read from `.env`:

| Mode | Command |
|---|---|
| `bundled-models` | `docker compose --env-file .env -f docker-compose.yml --profile bundled-models` |
| `llamacpp` | `docker compose --env-file .env --env-file .env.llamacpp -f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models` |
| `byo` | `docker compose --env-file .env -f docker-compose.yml`, and `-f docker-compose.host-endpoints.yml` when the embedding server is outside the stack |

The `Validate` screen shows this command without running it.

## Flow

`Start deploy` runs `deploy`:

1. When the project needs `docker-compose.host-endpoints.yml` and the file is missing, stop.
2. Run `config`, `build` and `up -d`, in this order. Stop at the first one that fails, with its error output.
3. Poll `GET http://<ORCHESTRATOR_HOST>:<ORCHESTRATOR_PORT>/health` every 2 seconds until it answers `200` with `status` `ok`. Any other answer counts as not ready. Stop after 120 seconds.
4. Send one live search to `POST /v1/search`, with the token budget of `DEFAULT_TOKEN_BUDGET`. Stop when it returns no passage, when `stats.reranked` is not `true`, or when `stats.tokens_returned` exceeds the budget.
5. Show `deploy complete` and read the dashboard state again.

A stop shows `failed:` with the reason and leaves the containers as they are.

- In a [managed project](managed-project.md#images) `build` has nothing to build, because the packaged Compose file names published images only. In a checkout it builds the first-party images from source.
- `GET /health` reports only the process of the orchestrator ([Agent interface](../agent-interface/README.md)). The search in step 4 is the step that uses the search engines and the model servers.

## Limits

- The steps run inside the handler of the button. The screen does not react to keys and shows the log only when the run ends.
- Only `DeployError` is shown on the screen. A missing `docker` program or an HTTP error of the search raises another exception, which the screen does not handle.
- The dashboard has no action that stops the stack, and `Deploy` writes no environment file.
- The search waits at most 90 seconds for its answer.

## Decision

- [A deployment waits for the process and then runs one live search](../../adr/0715-wait-for-the-process-then-run-one-live-search.md)
- [A managed project runs published images](../../adr/0700-managed-project-runs-published-images.md)
