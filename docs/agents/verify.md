# Verification playbook

How to prove a change against the running system. `verify` reads this page for Gate 2, and every implementer runs the Gate 1 commands at the end. Run every command from the repository root.

## Prerequisites and environment setup/teardown

- Python 3.13 in a virtual environment. Windows installs the `.txt` files, because the development locks pin `uvloop`, which has no Windows build:

  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  python -m pip install -e ".[dev]" -r orchestrator/requirements.txt -r orchestrator/requirements-dev.txt -r semantic-chunking-service/requirements.txt -r semantic-chunking-service/requirements-dev.txt
  ```

- Docker with Compose 2.33.1 or later, for the Compose renders, the release guard and the full stack.
- Isolation, set in the shell that runs the checks:

  | Variable | Value | Reason |
  |---|---|---|
  | `THORONDOR_HOME` | A new temporary directory | The CLI and its tests otherwise create `~/.thorondor` |
  | `COMPOSE_PROJECT_NAME` | `thorondor-verify` | The deployable Compose files name their project `thorondor`, so an unset value acts on a real deployment |
  | `PYTHONPATH` | The repository root | `scripts/mcp_conformance_server.py` imports `orchestrator` |

- Teardown: stop the processes you started and delete the temporary directory. For the full stack, run the `down` command of [the full stack check](#full-stack) in the shell that started it, because `COMPOSE_PROJECT_NAME` selects the project.

## Fast per-ticket / per-bug live checks

Pick the row that covers the changed behavior. Record the command, the response and what was faked.

| Changed behavior | Check | Expected signal |
|---|---|---|
| REST contracts, errors, MCP wire behavior | [Application with faked dependencies](#application-with-faked-dependencies) | Versioned response bodies, status codes, the four tools |
| Chunking and its fallback | [Chunking service alone](#chunking-service-alone) | `chunk_strategy` and `embedding_degraded` |
| CLI commands and dashboard screens | [Configurator](#configurator) | Printed status, exit code, files written under the temporary directory |
| Live discovery, crawling, reranking, egress, deployment | [Full stack](#full-stack) | `/health` is `ok` and a search returns passages with `stats.reranked=true` |
| Crawl-job restart recovery | `bash scripts/test-crawl-jobs-compose.sh`, which uses its own Compose project `thorondor-crawl-jobs-test` and deletes that project's volume | The script exits `0`: the interrupted probe exits `75` and the second run recovers the job |

### Application with faked dependencies

The server runs the real REST and MCP application; discovery, crawling, chunking and reranking are faked. The page cache and crawl jobs are disabled in it, so check an enabled cache or job in the full stack.

```powershell
python scripts/mcp_conformance_server.py --port 18091
```

```powershell
curl.exe -s http://127.0.0.1:18091/health
curl.exe -s -X POST http://127.0.0.1:18091/v1/fetch -H "content-type: application/json" -d '{"urls":["https://example.com"]}'
```

### Chunking service alone

```powershell
$env:LOG_LEVEL = 'INFO'; $env:CHUNKER_DEFAULT_STRATEGY_VERSION = 'cluster-semantic@1'
$env:EMBEDDING_ENDPOINT = 'http://127.0.0.1:9'; $env:EMBEDDING_MODEL = 'unreachable'; $env:EMBEDDING_API_KEY = ' '
$env:EMBEDDING_BATCH_SIZE = '64'; $env:EMBEDDING_CONCURRENCY = '4'; $env:EMBEDDING_TIMEOUT_S = '2'
$env:CHUNKER_MAX_SEGMENTS_DP = '10000'; $env:REWARD_CACHE_MAX_SIZE = '1000'
python -m uvicorn chunking.app:app --app-dir semantic-chunking-service --port 18092
```

From a second shell, with a text long enough to need the embedding server:

```powershell
$text = (1..12 | ForEach-Object { "Paragraph $_ has several plain words about one topic. " * 8 }) -join "`n`n"
Invoke-RestMethod http://127.0.0.1:18092/chunk -Method Post -ContentType 'application/json' -Body (@{ text = $text } | ConvertTo-Json)
```

The response has `chunk_count` `3`, `chunk_strategy` `cluster-semantic-greedy-token` and `embedding_degraded` `true`, because the embedding server is unreachable.

### Configurator

```powershell
thorondor doctor
thorondor
```

`doctor` prints the project, the mode, the endpoints and the open issues. The dashboard writes only under `THORONDOR_HOME`, except `Wire MCP`, which writes the configuration of the agent clients in the home directory: exercise that screen through `thorondor_cli/tests/test_harness.py` instead.

### Full stack

The stack runs the llama.cpp model servers on the CPU. The first run downloads the images and about 1.3 GB of model files. Set the isolation variables of [the prerequisites](#prerequisites-and-environment-setupteardown) first: without `COMPOSE_PROJECT_NAME`, the deploy and `down` commands act on the Compose project `thorondor`.

```powershell
Copy-Item .env.example .env
Copy-Item .env.llamacpp.example .env.llamacpp
thorondor --project-dir . download-models
.\scripts\deploy-llamacpp.ps1
```

The script waits for `/health` and ends with a live search. Run the checks that need the stack one after another, put back anything a check stops, and stop the stack last. Set `ORCHESTRATOR_PORT` in `.env` when port `8080` is in use. Stop the stack, keeping its volumes, with:

```powershell
docker compose --env-file .env --env-file .env.llamacpp -f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models down
```

## Human-gated full sweeps

Never run these without the repository owner's authorization for that exact run:

- Any command against a deployment other than `thorondor-verify`, including `thorondor uninstall`, which deletes the volumes of the Compose project `thorondor`.
- The `bundled-models` profile, which needs an NVIDIA GPU.
- `.\scripts\sonar.ps1`, which replaces the analysis on the SonarQube server.
- The `publish-images` workflow, a release tag, or any other push to the image registry.
- More than ten live searches in one verification session: each one queries public search engines.
- The [endurance check](#endurance-check), which asks 112 searches of a deployment that agents use.

### Endurance check

`scripts/endurance.py` proves that a running deployment keeps answering for 48 hours without anyone touching it. It sends ten fixed questions in turn over the [stdio route](../specification/agent-interface/stdio-routes.md) of the agents and starts their command anew for each search. There are 96 starts, one every 30 minutes counted from the first one. Every twelfth start is three searches at once, so the plan has 112 searches.

The bar: at least 107 searches are answered with five or more passages, and the median time of the searches with passages is at most 15 seconds. A search that failed or was missed counts as not answered.

**No run of 48 hours has finished.** The first one is in progress, so it is not proven that a deployment keeps answering for two days. Its state and its result are in [ticket 34](https://github.com/FeanorsCodeSL/thorondor/issues/34).

[Why the check has this length and this bar](../adr/0913-a-deployment-proves-itself-over-two-days.md). Run it on the Docker host of the deployment. It needs Python 3.11 or later and no package, so the file alone is enough. Pause the job that [updates SearXNG](../specification/deployment/upgrades.md#let-searxng-update-itself) until the check has ended.

1. Name the command that the agents use, and try it with one burst of three searches:

   ```sh
   COMMAND='sudo -n docker exec -i <container> python -c "from orchestrator.mcp_server import main; main()"'
   python3 endurance.py run --trial --log trial.jsonl --command "$COMMAND"
   python3 endurance.py summary trial.jsonl
   ```

   The summary has to show `answered` `3`. It exits `1`, because three searches cannot meet the bar.

2. Start the check detached, so that it outlives the SSH session. A new run needs a new log file:

   ```sh
   nohup python3 endurance.py run --log endurance.jsonl --command "$COMMAND" > endurance.out 2>&1 < /dev/null &
   ```

3. After a restart of the host, set `COMMAND` again and go on with the plan of the log. Starts whose time has passed are missed, and no search is asked twice:

   ```sh
   nohup python3 endurance.py run --resume --log endurance.jsonl --command "$COMMAND" >> endurance.out 2>&1 < /dev/null &
   ```

4. Read the result at any time with `python3 endurance.py summary endurance.jsonl`, or with `--json` for an agent:

   | Exit code | Meaning |
   |---|---|
   | `0` | The run is finished and meets the bar |
   | `1` | The bar is not met, or is out of reach before the end |
   | `2` | The log is missing or has no plan |
   | `3` | The run is not finished |

Go back to the previous version of the deployment as soon as the summary says `rollback advised`. It does so when, at any point from the 20th search on, fewer than 80 of 100 searches had been answered; the advice stays when the share recovers. Between that and the bar, keep the version and work on the cause.

The first line of the log is the plan. Each further line is one search, written when it ends: its planned and real start, `seconds` from the call to the answer, and `passages`, `cited_urls` and the source fields of `stats`, or `error`. The time limit of a search is four minutes, longer than the stdio route waits with the default deadlines. A search without a line counts as missed when that time has passed since its planned start. A run refuses a log that another run writes.

## Gate 1 deterministic checks reference

The commands are independent; run them side by side.

- `python -m pytest semantic-chunking-service/tests orchestrator/tests -q`
- `python -m pytest thorondor_cli/tests -q`
- `python -m ruff check thorondor_cli`
- `python scripts/docs/check_knowledge_base.py`, which the release guard also runs
- `.\scripts\check-release-guard.ps1`, or `bash scripts/check-release-guard.sh`
- `docker compose --env-file .env.example -f docker-compose.yml --profile bundled-models config -q`
- `docker compose --env-file .env.example --env-file .env.llamacpp.example -f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models config -q`
- `docker compose --env-file .env.example --env-file .env.production.example -f docker-compose.production.yml config -q`

The `mcp-conformance` job of `.github/workflows/release-guard.yml` also runs the pinned MCP conformance profile on every push and pull request.
