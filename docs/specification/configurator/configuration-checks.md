# Configuration checks
[Configurator](README.md) · [System specification](../README.md)

This page owns the checks that find problems in a project, and the three places that report them: the dashboard, the `Validate` screen and `thorondor doctor`. Read it before you change `compute_issues` in `thorondor_cli/state.py`, `thorondor_cli/tui/screens/validate.py` or `doctor` in `thorondor_cli/app.py`.

## Checks

Each issue has a label, a severity and the action that solves it. The checks read files only.

| Condition | Action named | Severity |
|---|---|---|
| `docker-compose.yml`, `docker-compose.llamacpp.yml` or `searxng/settings.yml` is missing | `Manual repair` | error |
| Project Compose files (`docker-compose.yml`, `docker-compose.llamacpp.yml`, `docker-compose.host-endpoints.yml`) or `.env` reference retired `chunker`, `egress-proxy`, `bundled-models` or `THORONDOR_TEI_IMAGE`; label points to [the upgrade guide](../deployment/upgrades.md#upgrade-an-incompatible-legacy-managed-project) and leaves all files untouched | `Manual repair` | error |
| `.env` does not exist | `Mode` | warning |
| `.env` lacks keys of the template; the label gives their number | `Validate` | error |
| `SEARXNG_SECRET` is blank | `Mode` | warning |
| `CRAWL4AI_API_KEY` is blank | `Mode` | warning |
| A key of `INTEGER_KEYS`, `FLOAT_KEYS` or `BOOL_KEYS` has a value of another type | `Search/crawl` | error |
| The mode is `byo` and `EMBEDDING_ENDPOINT` is blank | `Endpoints` | error |
| The mode is `byo` and `RERANKER_ENDPOINT` is blank | `Endpoints` | error |
| A BYO model endpoint names `host.docker.internal`, so a deployment adds the [host overlay](endpoints-and-host-overlay.md) | `Validate` | warning |
| The mode is `llamacpp` and a model file is missing | `Mode` | error |
| No agent client is wired; only the dashboard checks this | `MCP` | info |

- The template is `.env.example` of the project folder when that file exists, as in a checkout, and the packaged template otherwise.
- A boolean key accepts `1`, `0`, `true`, `false`, `yes`, `no`, `on` and `off` in any case.

## Where they are reported

- **Dashboard**: the `Status` area lists `Manual repair` issues first. In mode `llamacpp` a line that names the missing model files comes before every issue.
- **`Validate` screen**: every issue with its action, or `✓ env completeness checks passed`, and the start of the `docker compose` command that a deployment uses. `Refresh` runs the checks again. The screen writes nothing and runs no command.
- **`thorondor doctor`**: the project folder, `.env`, the mode, the profile, the embedding and reranker endpoints, whether the overlay is used, and then the issues or `status: ready`. It exits `1` when an issue is an error or the project folder cannot be used, and `0` otherwise, warnings included. It opens the project like the dashboard does, so it creates a [managed project](managed-project.md) that does not exist yet.

## Limits

- No check contacts Docker, a model server or the running stack.
- The type checks cover only the keys in the three sets of `thorondor_cli/state.py`, and no check compares a number with a range. The [settings loader](../deployment/README.md) of the orchestrator applies its own rules when the stack starts.
