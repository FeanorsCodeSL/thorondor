# Code findings of the configurator

Line numbers are those of this branch, which has the code of `c831736`. "Note" is `research/thorondor-cli.md`.

| Location | Effect | Evidence | Source |
|---|---|---|---|
| `thorondor_cli/deploy.py:165`, `thorondor_cli/templates/env.example:12-14` | A managed project selects first-party images `0.1.0`, which do not serve `/health`, and the deployment waits for it, so it fails after 120 seconds | Note: published tags and the `v0.1.0` source; the images were not run | Note, S17 |
| `thorondor_cli/assets/docker-compose.yml:32-128` | The orchestrator of a managed project does not receive `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`; values in `.env` have no effect and the defaults of the code apply | `docker-compose.yml:133-134` passes both | Note, S1 |
| `thorondor_cli/app.py:223-226` | `uninstall` runs `down --volumes` before it checks the managed marker, so on a checkout it deletes the volumes and then refuses. Both Compose files name the project `thorondor`, so removing one also targets the other | `docker-compose.yml:1`, `thorondor_cli/assets/docker-compose.yml:1` | Note, S3 |
| `thorondor_cli/project.py:72-88`, `thorondor_cli/project.py:114` | With `THORONDOR_HOME` set to a folder that holds other files, the command adds its files and its marker there, and `uninstall` later deletes the whole folder, the other files included | `thorondor doctor` with such a folder wrote the marker beside an existing file; the deletion is read from `shutil.rmtree(root)` | new |
| `thorondor_cli/state.py:127-134`, `thorondor_cli/tui/screens/model_mode.py:136-153` | Choosing `BYO endpoints` in a new project saves the bundled endpoints again, and the mode stays `bundled-models` | Reproduced with Textual's test driver | Note, S4 |
| `thorondor_cli/tui/screens/model_mode.py:95-96`, `thorondor_cli/tui/screens/model_mode.py:249-252` | The screen tells the person to press `Apply` to fetch missing model files, but `Apply` saves `byo` and downloads nothing | Read from the code | Note, S5 |
| `thorondor_cli/state.py:132-134` | A project with the embedding endpoint of the stack and an external reranker, or the reverse, is `byo`: no profile is active, the model container it needs does not start, and no check reports it | `compose_args` for such a project held neither a profile nor the overlay | new |
| `thorondor_cli/state.py:130-131`, `thorondor_cli/assets/docker-compose.llamacpp.yml:6` | In mode `llamacpp`, another reranker address entered in `Endpoints` is saved and shown on the dashboard, but the Compose file sets `http://reranker:8080`, so the container ignores it | `docker compose config` with another `RERANKER_ENDPOINT` in `.env` | new |
| `thorondor_cli/tui/screens/deploy.py:49-62` | The deployment runs inside the button handler: the interface freezes and the log appears at the end | Read from the code | Note, S6 |
| `thorondor_cli/deploy.py:69-75`, `thorondor_cli/deploy.py:122-129`, `thorondor_cli/tui/screens/deploy.py:56` | Only `DeployError` is caught, so a missing `docker` program or an HTTP error of the search escapes the handler | Read from the code | Note, S6 |
| `thorondor_cli/tui/screens/endpoint_form.py:79-95` | `Test connection` also runs inside its handler, so the interface freezes for up to 30 seconds per server | Read from the code and `thorondor_cli/probe.py:46-51` | new |
| `thorondor_cli/deploy.py:78-81` | With `ORCHESTRATOR_HOST=0.0.0.0` the deployment polls `http://0.0.0.0:<port>`, which may fail on Windows | Not run | Note, S21 |
| `thorondor_cli/harness/common.py:15-16` | The written address is always `http://localhost:8080`; after a change of `ORCHESTRATOR_PORT` the entry names the wrong port | Read from the code | Note, S7 |
| `thorondor_cli/tui/screens/harness.py:48-67`, `thorondor_cli/tui/screens/harness.py:79-88` | Wired clients start checked and the delivery starts at `stdio`, so `Apply` turns an HTTP entry into a `stdio` one and drops variables added by hand. Clearing a check mark removes no entry | With Textual's test driver the screen opened with the wired clients checked and `stdio` selected; the rest is read from the code | Note, S8 |
| `thorondor_cli/harness/__init__.py:22-28` | A client counts as wired when its file contains the text `thorondor` anywhere, a project path included | Read from the code | Note, S9 |
| `thorondor_cli/harness/codex.py:40-44` | The replacement stops at the next line that starts with `[`, so an existing `[mcp_servers.thorondor.env]` table stays beside the new inline `env` and the TOML becomes invalid | Read from the code | Note, S10 |
| `thorondor_cli/harness/opencode.py:26-27`, `thorondor_cli/harness/codex.py:18` | HTTP delivery writes `type` `http` for OpenCode and Codex; whether both clients accept it is unverified | Not checked against the clients | Note, S22 |
| `thorondor_cli/probe.py:80` | The test appends `/v1/embeddings` to every address, so an address that ends in `/v1` fails the test although the chunker accepts it | `semantic-chunking-service/chunking/embedding_function.py:41-45` | Note, S11 |
| `thorondor_cli/state.py:272-273`, `thorondor_cli/state.py:311` | A `localhost` LLM endpoint is not rewritten, so inside the container it points at the container | A save with three `localhost` endpoints rewrote two | Note, S12 |
| `thorondor_cli/state.py:19-52` | The type checks omit the `SITE_*`, `ROBOTS_CACHE_TTL_S`, `MAX_ROBOTS_BYTES` and `MAX_SITEMAP_*` keys that the `Search/crawl` screen edits | A save of `MAX_SITEMAP_BYTES=abc` raised no issue | Note, S13 |
| `thorondor_cli/envfile.py:73` | A double-quoted value with a character outside ASCII changes each time it is read, and a save writes the changed value back | `Fëanor bot` came back as `FÃ«anor bot` after one read and changed again after the next save | new |
| `thorondor_cli/envfile.py:119-128` | A value with `$` is written as it is, and Docker Compose expands it, so an API key `ab$cd` reaches the container as `ab` | `docker compose config` of a managed project | new |
| `thorondor_cli/envfile.py:165-169` | A save removes every comment of the environment file | Read from the code | new |
| `thorondor_cli/tui/screens/model_mode.py:121-128`, `thorondor_cli/tui/screens/model_mode.py:163-167`, `thorondor_cli/models.py:148-149` | With a model path in a subfolder whose file is missing, `llamacpp (GGUF)` calls itself until Python stops it and shows `Cannot read llamacpp template: maximum recursion depth exceeded` | Reproduced with Textual's test driver | new |
| `thorondor_cli/tui/screens/model_mode.py:163-167` | The buttons verify no checksum when both files exist, so the mode is saved with a wrong file; only the command and a run with one missing file verify | Read from the code | new |
| `thorondor_cli/state.py:378`, `thorondor_cli/models.py:58` | An empty model file counts as present for a save and as missing for a download, so the mode is saved with it | Read from both conditions | new |
| `thorondor_cli/tui/screens/model_mode.py:104-107`, `thorondor_cli/models.py:107-115` | `Cancel download` marks the worker as cancelled, but the download loop does not check for it, so the transfer may go on | Not run | Note, S20 |
| `thorondor_cli/app.py:199-204` | `uninstall` passes no profile to `down`, so the model containers of an active profile may survive | Not run; depends on Docker Compose | Note, S19 |
| `thorondor_cli/tests/test_app_cli.py:97` | The test opens the default project, so the suite creates `~/.thorondor` unless `THORONDOR_HOME` is set | Read from the code | Note, S15 |
| `thorondor_cli/catalog.py:23`, `thorondor_cli/probe.py:54`, `thorondor_cli/probe.py:94`, `thorondor_cli/harness/claude_code.py:10` | Only tests call `list_models` and `probe_llm`; nothing calls the catalog or the `workspace` scope | Search over `thorondor_cli/` | Note, S16 |
| `thorondor_cli/probe.py:99-112`, `thorondor_cli/state.py:149-161` | `rewrite_host_for_docker` exists twice. `test_host_rewrite_preserves_scheme_port_path_query` covers the copy that only the preview of the form uses | Both functions have the same body | new |

The note's S2 is about `scripts/deploy-llamacpp.sh` and `scripts/deploy-llamacpp.ps1`, which ticket 09 owns, and S14 is about `thorondor_cli/mcp_proxy.py`, which ticket 07 owns.

## Actions without a test

A person can do each of these, and no test proves it, so no story describes it.

| Action | Source | What the tests cover instead |
|---|---|---|
| Check a project with `thorondor doctor` | `thorondor_cli/app.py:60` | `compute_issues`, through `test_load_draft_tolerates_missing_partial_and_malformed_env` |
| Choose `BYO endpoints`, or press `Apply`, on the `Mode` screen | `thorondor_cli/tui/screens/model_mode.py:84-96` | `persist_env_changes` with mode `byo` |
| Cancel a running download | `thorondor_cli/tui/screens/model_mode.py:104` | None |
| Save the `Endpoints` form | `thorondor_cli/tui/screens/endpoint_form.py:97` | `persist_env_changes`, and leaving the form with `Esc` |
| Press `Test connection` | `thorondor_cli/tui/screens/endpoint_form.py:79` | `probe_embedding` and `probe_reranker` |
| Save the `Search/crawl` form | `thorondor_cli/tui/screens/search_settings.py:83` | Opening the screen |
| Read the issues and the Compose command on the `Validate` screen | `thorondor_cli/tui/screens/validate.py:55` | Opening the screen, and `compose_args` |
| Follow the progress, or read a failure, on the `Deploy` screen | `thorondor_cli/tui/screens/deploy.py:49` | Opening the screen, and `deploy` |
| Run an install script | `scripts/install.sh:12`, `scripts/install.ps1:13` | The text of both scripts |
| Remove the command with `thorondor uninstall` | `thorondor_cli/app.py:234-249` | `uninstall(keep_tool=True)` |

These parts of actions that have a story are not covered either:

| Part | Source | What the tests cover instead |
|---|---|---|
| Press the button `bundled-models (TEI)` | `thorondor_cli/tui/screens/model_mode.py:84` | The save method behind it |
| Type `--keep-tool` on the command line | `thorondor_cli/app.py:279` | `uninstall(keep_tool=True)` |
| Discard typed text with `Esc` | `thorondor_cli/tui/screens/endpoint_form.py:76` | `Esc` without typed text |
| Connect OpenCode from the screen, or over HTTP | `thorondor_cli/tui/screens/harness.py:87-88` | `wire_opencode` with `stdio` |
| Find the `.bak` copy of a changed client file | `thorondor_cli/harness/common.py:31-36` | None |
| A deployment that fails because the search was not reranked or exceeded the budget | `thorondor_cli/deploy.py:136-139` | The failure without passages |
