# Deploy scripts
[Deployment](README.md) · [System specification](../README.md)

What `deploy` and `deploy-llamacpp` do, step by step, in PowerShell and in Bash. Read this page before you run or change one of the four scripts. Each one changes to the repository root first and works on a source checkout; the [configurator](../configurator/README.md) deploys published images instead.

## Requirements

- Docker with Compose. The Compose files need the versions named in [upstream components](upstream-components.md#docker).
- Bash scripts: `curl` and `python3`.
- `deploy-llamacpp`: both model files under `models/`, or the `thorondor` command on `PATH`.

## Flow of `deploy`

1. Copy `.env.example` to `.env` when `.env` does not exist.
2. Generate `SEARXNG_SECRET` and `CRAWL4AI_API_KEY` when they are blank ([secrets](secrets.md#flow)).
3. PowerShell only: stop when `ORCHESTRATOR_HOST` or `ORCHESTRATOR_PORT` is blank in `.env`, and build the health and search URLs from them.
4. Run `docker compose config`, `build` and `up -d` with the profile `bundled-models`, or the one you select.
5. Request `/health` every 2 seconds, at most 60 times, until `status` is `ok`. After the last attempt the script fails.
6. Run the [smoke check](smoke-check.md), unless you skip it.

## Flow of `deploy-llamacpp`

1. Create `.env` from its template as above, and `.env.llamacpp` from `.env.llamacpp.example`.
2. Stop when `LLAMACPP_EMBEDDING_MODEL` or `LLAMACPP_RERANKER_MODEL` is blank in `.env.llamacpp`.
3. Map each path `/models/<file>` to `models/<file>` in the checkout. A path outside `/models/` is not checked.
4. When a file is missing, run `thorondor download-models`, then check the files again and stop if one is still missing. The command receives no `--project-dir`, so it writes to the managed project and not to the checkout: run `thorondor --project-dir . download-models` before the script.
5. Deploy `docker-compose.yml` with `docker-compose.llamacpp.yml`, the env files `.env` and `.env.llamacpp`, and the profile `llamacpp-models`. PowerShell calls `deploy.ps1` with these values; Bash repeats the steps of `deploy.sh` in its own code.

## How the two platforms differ

| Subject | PowerShell | Bash |
|---|---|---|
| Options | Parameters `-ComposeFiles`, `-EnvFiles`, `-Profile`, `-HealthUrl`, `-SearchUrl` and `-SkipSmoke`; `deploy-llamacpp.ps1` lacks the first two. `PROFILE` (not in `deploy-llamacpp.ps1`), `HEALTH_URL` and `SEARCH_URL` set defaults | Only the [shell variables](configuration.md#scripts-and-host-programs) `COMPOSE_FILE`, `PROFILE`, `HEALTH_URL`, `SEARCH_URL` and `SKIP_SMOKE=1`; `deploy-llamacpp.sh` ignores `COMPOSE_FILE` |
| Compose and env files | Any number of each | `deploy.sh` takes one Compose file and lets Compose read `.env` |
| No profile | `-Profile ""` | Not possible: an empty `PROFILE` selects the default profile |
| Health URL | `http://<ORCHESTRATOR_HOST>:<ORCHESTRATOR_PORT>/health` from `.env` | `http://localhost:8080/health`; set `HEALTH_URL` when the port differs |
| Search URL | `/search` at the same address | `http://localhost:8080/search`, or `/v1/search` in `deploy-llamacpp.sh`; set `SEARCH_URL` when the port differs |
| A failing Compose command | Not detected: the script continues with the health check | The script stops |
| Files passed to the smoke check | The Compose files, env files, profile and URLs of the deployment | Exported variables only; `deploy-llamacpp.sh` passes `SEARCH_URL`, so the smoke check starts the base stack with `bundled-models` |
| Start of the smoke script | `smoke.ps1` runs in the same process | `scripts/smoke.sh` is executed as a file and is committed without the execute bit |

On Bash, start the llama.cpp stack with `SKIP_SMOKE=1 bash scripts/deploy-llamacpp.sh`, because of the last two rows.

## Limits

- No test and no workflow runs these scripts. The release guard only checks that both `deploy` scripts require `status` `ok` and that no deploy or smoke script names `/healthz` or `/livez`; it reads `deploy` and `smoke`, not `deploy-llamacpp`.
- No script deploys `docker-compose.production.yml`.

## Decision

- [The deploy and smoke scripts stay beside the dashboard](../../adr/0805-scripts-beside-the-dashboard.md)
