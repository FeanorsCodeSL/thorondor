# Deploy scripts
[Deployment](README.md) · [System specification](../README.md)

What `deploy` and `deploy-llamacpp` do, step by step, in PowerShell and in Bash. Read this page before you run or change one of the four scripts. Each one changes to the repository root first and works on a source checkout; the [configurator](../configurator/README.md) deploys published images instead.

## Requirements

- Docker with Compose. The Compose files need the versions named in [upstream components](upstream-components.md#docker).
- Bash scripts: `curl` and `python3` (or `python`, or `PYTHON`).
- When `llamacpp-models` is active: both model files under `models/`, or the `thorondor` command on `PATH`.

## Flow of `deploy`

Both `scripts/deploy.ps1` and `scripts/deploy.sh` default to the `llamacpp-models` stack (`docker-compose.yml` + `docker-compose.llamacpp.yml`, `.env` + `.env.llamacpp`, profile `llamacpp-models`) and support explicit BYO deployment with an empty profile (`-Profile ""` or `--profile ""` / `PROFILE=""`, defaulting to `docker-compose.yml` and `.env`).

1. Copy `.env.example` to `.env` when `.env` is in the active env files and absent, and copy `.env.llamacpp.example` to `.env.llamacpp` when `llamacpp-models` or `.env.llamacpp` is active and absent.
2. Generate `SEARXNG_SECRET` and `CRAWL4AI_API_KEY` in `.env` when they are blank ([secrets](secrets.md#flow)).
3. When `llamacpp-models` is active, require `LLAMACPP_EMBEDDING_MODEL` and `LLAMACPP_RERANKER_MODEL` in `.env.llamacpp`, check each `/models/<file>` path under `./models/`, run `thorondor --project-dir . download-models` if any file is missing, and stop if any file is still missing afterward.
4. When `HEALTH_URL` or `SEARCH_URL` is blank, require `ORCHESTRATOR_HOST` and `ORCHESTRATOR_PORT` in `.env` and build `http://<ORCHESTRATOR_HOST>:<ORCHESTRATOR_PORT>/health` and `/v1/search`.
5. Run `docker compose config`, `build` and `up -d` with the active `--env-file`, `-f` and optional `--profile` options, failing immediately on any non-zero exit code.
6. Request `/health` every 2 seconds, at most 60 times, until `status` is `ok`. After the last attempt the script fails and prints `docker compose ps`.
7. Unless skipped (`-SkipSmoke` / `--skip-smoke` / `SKIP_SMOKE=1`), invoke the [smoke check](smoke-check.md) forwarding the active Compose files, env files, profile, `HEALTH_URL` and `SEARCH_URL`.

## Flow of `deploy-llamacpp`

`scripts/deploy-llamacpp.ps1` and `scripts/deploy-llamacpp.sh` ensure `.env` and `.env.llamacpp` exist, download any missing GGUF files into `./models/` via `thorondor --project-dir . download-models`, and delegate to `deploy.ps1` / `deploy.sh` with `docker-compose.yml`, `docker-compose.llamacpp.yml`, `.env`, `.env.llamacpp` and the selected profile (`llamacpp-models` by default).

## Options on both platforms

| Subject | PowerShell (`deploy.ps1`) | Bash (`deploy.sh`) |
|---|---|---|
| Compose files | Repeatable `-ComposeFiles` | Repeatable `-f` / `--compose-file` (or `COMPOSE_FILE`) |
| Env files | Repeatable `-EnvFiles` | Repeatable `--env-file` (or `ENV_FILE`) |
| Profile | `-Profile` (or `PROFILE`); default `llamacpp-models`; `-Profile ""` for BYO | `--profile` (or `PROFILE`); default `llamacpp-models`; `--profile ""` or `PROFILE=""` for BYO |
| Health and search URLs | `-HealthUrl`, `-SearchUrl` (or `HEALTH_URL`, `SEARCH_URL`) | `--health-url`, `--search-url` (or `HEALTH_URL`, `SEARCH_URL`) |
| Skip smoke | `-SkipSmoke` | `--skip-smoke` (or `SKIP_SMOKE=1`) |
| Compose failure handling | Checks `$LASTEXITCODE` on every native `docker` and `thorondor` call | `set -euo pipefail` stops immediately |
| Smoke forwarding | Invokes `smoke.ps1` with active files, profile and URLs | Executes `scripts/smoke.sh` (mode `100755`) with active files, profile and URLs |

## Limits

- No script deploys `docker-compose.production.yml`.
- `orchestrator/tests/test_smoke_scripts.py` tests both Bash and PowerShell deploy and smoke scripts against local stubs without contacting Docker or the network; live deployment is verified by the [full stack check](../../agents/verify.md#full-stack).

## Decision

- [The deploy and smoke scripts stay beside the dashboard](../../adr/0805-scripts-beside-the-dashboard.md)
- [llama.cpp is the sole bundled model profile](../../adr/0818-llamacpp-is-the-sole-bundled-model-profile.md)
