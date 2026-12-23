# Configurator
[System specification](../README.md)

The `thorondor` command and its dashboard, with which a person sets up, deploys and connects Thorondor. Read this page before you change a command, a screen, the project folder, the model download, the wiring of agent clients or an install script. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- The `thorondor` command, its dashboard and the two install scripts.
- The project folder: which one is used, the packaged files it starts from and the images they select.
- How a save changes `.env`, `.env.llamacpp` and `docker-compose.host-endpoints.yml`.
- The two model modes (`llamacpp` and `byo`) and the download of the llama.cpp model files.
- The deployment that the dashboard runs, and the removal of a project.
- The MCP entry written into the configuration of Claude Code, Codex and OpenCode.

The package also contains the command `thorondor-mcp`, which [Agent interface](../agent-interface/README.md) owns. The meaning and the defaults of the environment variables, the images and the deploy scripts belong to [Deployment](../deployment/README.md), and the networks to [URL safety](../url-safety/README.md).

## How it behaves

- One line [installs](installation-and-removal.md#install) both commands. [`thorondor uninstall`](installation-and-removal.md#remove) verifies the `.thorondor-managed` ownership manifest and active Compose working-directory ownership, deletes the Compose project with its volumes, removes only the manifest-recorded files, and removes the commands unless `--keep-tool` is passed.
- The command works on one [project folder](managed-project.md#selection). It creates and completes its own folder, which runs published images, and it accepts a checkout.
- The [dashboard](dashboard.md) shows the settings on disk, keeps no unsaved change and is driven with the arrow keys and `Enter`.
- The [configuration checks](configuration-checks.md) read files only. The dashboard, the `Validate` screen and `thorondor doctor` report them.
- A [save](settings-files.md#flow) keeps the existing values, adds the missing keys and fills the two generated secrets when they are blank.
- The [mode](model-modes.md) is read from the endpoints in `.env` and selects the Compose profile and files.
- The [download](model-download.md) verifies the checksum of a model file before the file reaches its final name, and never replaces an existing file.
- For a person's own host-local model server, a save writes the [host overlay](endpoints-and-host-overlay.md#host-overlay), and `localhost` becomes `host.docker.internal`.
- A [deployment](stack-deployment.md#flow) runs `config`, `build` and `up -d`, waits for `/health` and sends one live search.
- [Wiring](agent-client-wiring.md) adds or replaces one entry in the file of each selected client and keeps a backup copy.

The product contracts say what a person can do, and which test proves it: [install and project](stories/install-and-project.md), [dashboard](stories/dashboard.md), [models](stories/models.md), [settings](stories/settings.md), [deploy](stories/deploy.md) and [agent clients](stories/agent-clients.md).

## Where to change it

| Change | Start in |
|---|---|
| A command, an option or its output | `thorondor_cli/app.py` |
| The project folder or its packaged files | `thorondor_cli/project.py`, `thorondor_cli/assets/`, `thorondor_cli/templates/` |
| The home screen, its menu or its keys | `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/tui/screens/navigation.py` |
| The colors and the layout | `thorondor_cli/tui/thorondor.tcss` |
| A form | Its module in `thorondor_cli/tui/screens/` |
| A check, a mode, the values of a save or the host overlay | `thorondor_cli/state.py` |
| The format of an environment file | `thorondor_cli/envfile.py` |
| A generated secret | `thorondor_cli/secret.py` |
| The model files, their sources and checksums | `thorondor_cli/models.py` |
| The connection test | `thorondor_cli/probe.py` |
| The steps of a deployment | `thorondor_cli/deploy.py` |
| An agent client or its entry | `thorondor_cli/harness/` |
| The installation | `scripts/install.sh`, `scripts/install.ps1` |

`thorondor_cli/catalog.py` holds presets of model servers that no other module uses.

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Installation and removal](installation-and-removal.md) | `scripts/install.sh`, `scripts/install.ps1`, `thorondor_cli/app.py`, `thorondor_cli/project.py` | `thorondor_cli/tests/test_app_cli.py`, `thorondor_cli/tests/test_project.py` |
| [Managed project](managed-project.md) | `thorondor_cli/project.py` | `thorondor_cli/tests/test_project.py`, `thorondor_cli/tests/test_tui_state.py`, the release guard |
| [Dashboard](dashboard.md) | `thorondor_cli/tui/app.py`, `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/tui/screens/navigation.py` | `thorondor_cli/tests/test_tui_dashboard.py` |
| [Configuration checks](configuration-checks.md) | `thorondor_cli/state.py`, `thorondor_cli/tui/screens/validate.py`, `thorondor_cli/app.py` | `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_tui_dashboard.py` |
| [Settings files](settings-files.md) | `thorondor_cli/envfile.py`, `thorondor_cli/state.py`, `thorondor_cli/secret.py`, `thorondor_cli/tui/screens/search_settings.py` | `thorondor_cli/tests/test_envfile.py`, `thorondor_cli/tests/test_secret.py`, `thorondor_cli/tests/test_tui_state.py` |
| [Model modes](model-modes.md) | `thorondor_cli/state.py`, `thorondor_cli/tui/screens/model_mode.py` | `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_tui_forms.py` |
| [Model download](model-download.md) | `thorondor_cli/models.py`, `thorondor_cli/app.py`, `thorondor_cli/tui/screens/model_mode.py` | `thorondor_cli/tests/test_models.py`, `thorondor_cli/tests/test_app_cli.py`, `thorondor_cli/tests/test_tui_forms.py` |
| [Endpoints and host overlay](endpoints-and-host-overlay.md) | `thorondor_cli/tui/screens/endpoint_form.py`, `thorondor_cli/probe.py`, `thorondor_cli/state.py` | `thorondor_cli/tests/test_probe.py`, `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_tui_forms.py` |
| [Deployment from the dashboard](stack-deployment.md) | `thorondor_cli/deploy.py`, `thorondor_cli/tui/screens/deploy.py` | `thorondor_cli/tests/test_deploy.py` |
| [Agent client wiring](agent-client-wiring.md) | `thorondor_cli/harness/`, `thorondor_cli/tui/screens/harness.py` | `thorondor_cli/tests/test_harness.py`, `thorondor_cli/tests/test_tui_forms.py` |

Run the tests with `python -m pytest thorondor_cli/tests -q`, with `THORONDOR_HOME` set to a temporary folder: `test_download_models_subcommand_rejects_unknown_args` opens the default project. The live check is in the [verification playbook](../../agents/verify.md#configurator).

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A new project folder holds every file a deployment reads | `pytest thorondor_cli/tests/test_project.py` | `test_default_resolution_creates_managed_project` in `thorondor_cli/tests/test_project.py` |
| A folder that is not a project is refused | `pytest thorondor_cli/tests/test_tui_state.py` | `test_project_validation_rejects_missing_compose` in `thorondor_cli/tests/test_tui_state.py` |
| A saved `.env` holds every key of the template | `pytest thorondor_cli/tests/test_tui_state.py` | `test_persist_byo_writes_complete_env_and_host_overlay` in `thorondor_cli/tests/test_tui_state.py` |
| A save keeps an existing secret and the other keys of the file | `pytest thorondor_cli/tests/test_envfile.py` | `test_write_env_preserves_existing_secret_and_quotes_values` in `thorondor_cli/tests/test_envfile.py` |
| Mode `llamacpp` writes no `.env` while a model file is missing | `pytest thorondor_cli/tests/test_tui_state.py` | `test_llamacpp_missing_gguf_does_not_write_half_valid_env` in `thorondor_cli/tests/test_tui_state.py` |
| Incompatible legacy project files referencing retired services or keys are flagged as `Manual repair` errors without modifying files | `pytest thorondor_cli/tests/test_tui_state.py thorondor_cli/tests/test_app_cli.py` | `test_compute_issues_flags_legacy_project_files_without_modifying_them` in `thorondor_cli/tests/test_tui_state.py` and `test_doctor_exits_one_for_legacy_project_without_modifying_files` in `thorondor_cli/tests/test_app_cli.py` |
| The orchestrator gets the host overlay only for host-local BYO endpoints | `pytest thorondor_cli/tests/test_tui_state.py` | `test_compose_overlays_only_for_host_local_byo_endpoints` in `thorondor_cli/tests/test_tui_state.py` |
| A downloaded file with a wrong checksum is not installed | `pytest thorondor_cli/tests/test_models.py` | `test_download_model_rejects_checksum_mismatch_without_installing_file` in `thorondor_cli/tests/test_models.py` |
| An existing model file is never overwritten | `pytest thorondor_cli/tests/test_models.py` | `test_download_model_rejects_existing_checksum_mismatch_without_overwriting` in `thorondor_cli/tests/test_models.py` |
| A result of the connection test does not contain the API key | `pytest thorondor_cli/tests/test_probe.py` | `test_embedding_probe_maps_success_and_auth_error` in `thorondor_cli/tests/test_probe.py` |
| A deployment is ready only when `/health` reports `status` `ok` | `pytest thorondor_cli/tests/test_deploy.py` | `test_wait_for_health_requires_ok_status` in `thorondor_cli/tests/test_deploy.py` |
| Wiring Claude Code keeps its other MCP servers | `pytest thorondor_cli/tests/test_harness.py` | `test_claude_code_wire_preserves_unrelated_entries` in `thorondor_cli/tests/test_harness.py` |
| Wiring Codex twice leaves one entry | `pytest thorondor_cli/tests/test_harness.py` | `test_codex_wire_is_idempotent_and_can_switch_to_http` in `thorondor_cli/tests/test_harness.py` |
| Uninstall refuses unmanaged folders, checkouts, legacy markers and symlink escapes without calling Docker | `pytest thorondor_cli/tests/test_app_cli.py thorondor_cli/tests/test_project.py` | `test_uninstall_refuses_unmanaged_directory_and_checkout_without_calling_docker`, `test_uninstall_refuses_legacy_unmanifested_marker_without_calling_docker` and `test_uninstall_refuses_symlink_escape_without_calling_docker` in `thorondor_cli/tests/test_app_cli.py` |
| Uninstall aborts preserving files when Docker is unavailable, Compose ownership differs or `down` fails | `pytest thorondor_cli/tests/test_app_cli.py` | `test_uninstall_aborts_when_docker_is_unavailable_preserving_files`, `test_uninstall_aborts_when_container_working_dir_differs_preserving_files` and `test_uninstall_aborts_when_compose_down_fails_preserving_files` in `thorondor_cli/tests/test_app_cli.py` |
| Uninstall deletes only Thorondor-created files and preserves pre-existing and unrelated files | `pytest thorondor_cli/tests/test_app_cli.py thorondor_cli/tests/test_project.py` | `test_uninstall_includes_llamacpp_and_host_overlays_and_preserves_unrelated_files` in `thorondor_cli/tests/test_app_cli.py` and `test_ensure_managed_project_excludes_preexisting_files_and_preserves_them_on_removal` in `thorondor_cli/tests/test_project.py` |

## Surface

Every entry point runs with the rights of the local user account. The code asks for no login and no confirmation.

### Commands and options

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `thorondor` | Local user | Creates or completes the [managed project](managed-project.md); opens the dashboard | Full-screen dashboard; exit `0`, or `1` when the project cannot be used or Textual is not installed |
| `thorondor doctor` | Local user | Creates or completes the managed project | [Settings and issues](configuration-checks.md#where-they-are-reported) as text; exit `0` without errors, `1` otherwise, `2` for an unknown argument |
| `thorondor download-models` | Local user | Creates or completes the managed project; [downloads](model-download.md) the missing files into `<project>/models/` | Progress as text; exit `0`, `1` when it fails, `2` for an unknown argument |
| `thorondor uninstall [--keep-tool]` | Local user | [Verifies ownership and deletes](installation-and-removal.md#remove) the Compose containers and volumes, the manifest-recorded project files and, without `--keep-tool`, both commands; aborts without deleting files when verification or Docker shutdown fails | Text; exit `0`, `1` when it fails, `2` for an unknown argument |
| `thorondor --help`, `thorondor -h` | Local user | None | Usage; exit `0` |
| `thorondor <other word>` | Local user | None | `Unknown subcommand` on the error stream; exit `2` |
| `--project-dir PATH`, `--project-dir=PATH` | Local user | [Selects the project folder](managed-project.md#selection) for any command | Exit `2` when the path is missing |
| `scripts/install.sh`, `scripts/install.ps1` | Local user | [Install](installation-and-removal.md#install) `uv` when it is missing and both commands | The names of the commands |
| `thorondor-mcp` | Local user | Described in [Agent interface](../agent-interface/README.md) | Described in [Agent interface](../agent-interface/README.md) |

### Environment

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `THORONDOR_HOME` | Local user | Selects the default project folder | None |
| `HOME`, or `USERPROFILE` on Windows | Local user | Selects the home folder: the parent of `~/.thorondor` and of the [client configuration files](agent-client-wiring.md#entries) | None |
| `COMPOSE_PROJECT_NAME` | Local user | Not read by the command. Docker Compose inherits it and uses it instead of `thorondor` as the name of the Compose project, for a deployment and for `uninstall` | None |

### Screens

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| Home screen | Local user | None | [Settings, issues and wired clients](dashboard.md#home-screen) |
| `Mode`: `BYO endpoints`, `llamacpp (GGUF)`, `Download models`, `Cancel download`, `Apply`, `Cancel` | Local user | [Writes the mode](model-modes.md#mode-screen); [downloads](model-download.md) model files | Returns to the home screen after a save; status and progress text |
| `Endpoints`: seven fields, `Test connection`, `Save`, `Cancel` | Local user | [Writes the endpoints and the overlay](endpoints-and-host-overlay.md); the test sends two model requests | Returns to the home screen after a save; test results |
| `Search/crawl`: 21 fields, `Save`, `Cancel` | Local user | [Writes `.env`](settings-files.md#searchcrawl-screen) | Returns to the home screen after a save |
| `Validate`: `Refresh`, `Back` | Local user | None | [Issues](configuration-checks.md) and the start of the Compose command |
| `Deploy`: `Start deploy`, `Back` | Local user | [Runs Docker Compose](stack-deployment.md#flow) and one live search | Log text |
| `Wire MCP`: three check boxes, `Delivery`, `Apply`, `Cancel` | Local user | [Writes the client configuration](agent-client-wiring.md) and `.bak` copies | Returns to the home screen |
| `Refresh state` | Local user | None | The home screen, read again from disk |
| `Quit` | Local user | None | Closes the dashboard |

### Keys

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `Up`, `Down` | Local user | None | Previous or next action, table row, field or button |
| `Left`, `Right` on the home screen | Local user | None | Focus on the menu or on the table |
| `Enter` | Local user | Those of the selected action or button | Opens the action, presses the button, changes a check box or opens a list |
| `Space` | Local user | None | Changes a check box or opens a list |
| `Esc` in a screen | Local user | Cancels a running download | Back to the home screen without saving; an open list closes first |
| `Tab`, `Shift+Tab` | Local user | None | Next or previous field |
| `Ctrl+Q` | Local user | None | Closes the dashboard |
| `Ctrl+P` | Local user | None | The command palette of the Textual library |

## Architectural decisions

- [A managed project runs published images](../../adr/0700-managed-project-runs-published-images.md)
- [The command writes only the files a managed project lacks](../../adr/0701-write-only-absent-project-files.md)
- [A generated overlay maps host-local model servers for the orchestrator](../../adr/0716-generated-overlay-for-host-local-model-servers.md)
- [The mode is read from the endpoints](../../adr/0703-read-the-mode-from-the-endpoints.md)
- [A save merges, completes and restricts the environment files](../../adr/0704-merge-complete-and-restrict-environment-files.md)
- [The dashboard keeps no unsaved state](../../adr/0705-dashboard-keeps-no-unsaved-state.md)
- [A save generates a service secret only when it is blank](../../adr/0706-generate-a-service-secret-only-when-blank.md)
- [The connection test sends real model requests](../../adr/0707-connection-test-sends-real-model-requests.md)
- [Model files are pinned by revision and checksum and never overwritten](../../adr/0708-pin-model-files-and-never-overwrite-them.md)
- [Choosing llama.cpp downloads the missing models](../../adr/0709-choosing-llamacpp-downloads-the-missing-models.md)
- [The dashboard uses a menu and arrow keys, without letter shortcuts](../../adr/0710-menu-and-arrow-keys-without-letter-shortcuts.md)
- [Uninstall deletes the Compose volumes](../../adr/0711-uninstall-deletes-the-compose-volumes.md)
- [The install scripts install the command with uv from the Git repository](../../adr/0712-install-with-uv-from-the-git-repository.md)
- [Wire MCP preselects the stdio command](../../adr/0713-wire-mcp-preselects-the-stdio-command.md)
- [A deployment waits for the process and then runs one live search](../../adr/0715-wait-for-the-process-then-run-one-live-search.md)

## Topics

- [Installation and removal](installation-and-removal.md): what the install scripts run, and what `thorondor uninstall` deletes in which order.
- [Managed project](managed-project.md): which folder is used, the files it holds and the images they select.
- [Dashboard](dashboard.md): the home screen, when it reads the files and how the keyboard moves.
- [Configuration checks](configuration-checks.md): every check, its severity and where it is reported, `thorondor doctor` included.
- [Settings files](settings-files.md): how a save changes the environment files, and the keys of the `Search/crawl` screen.
- [Model modes](model-modes.md): the two modes, how the active one is recognized and what each one writes.
- [Model download](model-download.md): the two llama.cpp model files, their sources and their verification.
- [Endpoints and host overlay](endpoints-and-host-overlay.md): a person's own model servers, the connection test and the generated overlay.
- [Deployment from the dashboard](stack-deployment.md): the Compose command, the steps and when they fail.
- [Agent client wiring](agent-client-wiring.md): the files and entries that `Wire MCP` writes.
