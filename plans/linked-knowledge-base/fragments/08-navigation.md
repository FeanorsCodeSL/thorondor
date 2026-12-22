# Navigation rows of the configurator

## docs/README.md

| If you need to… | Start here |
|---|---|
| Install or remove the `thorondor` command | [Installation and removal](specification/configurator/installation-and-removal.md) |
| Know every command, option, screen and key of the configurator | [Configurator](specification/configurator/README.md#surface) |
| Use your own embedding or reranker server from the dashboard | [Endpoints and host overlay](specification/configurator/endpoints-and-host-overlay.md) |
| Connect Claude Code, Codex or OpenCode | [Agent client wiring](specification/configurator/agent-client-wiring.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change a command, a dashboard screen or the wiring of an agent client".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a command, an option or an install script | [Configurator](specification/configurator/README.md#commands-and-options), [Installation and removal](specification/configurator/installation-and-removal.md) | `thorondor_cli/app.py`, `scripts/install.sh`, `scripts/install.ps1` | `thorondor_cli/tests/test_app_cli.py` |
| Change the project folder, its packaged files or the images they select | [Managed project](specification/configurator/managed-project.md) | `thorondor_cli/project.py`, `thorondor_cli/assets/`, `thorondor_cli/templates/` | `thorondor_cli/tests/test_project.py`, the release guard |
| Change the home screen or its keys | [Dashboard](specification/configurator/dashboard.md) | `thorondor_cli/tui/app.py`, `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/tui/screens/navigation.py` | `thorondor_cli/tests/test_tui_dashboard.py` |
| Change a check, the `Validate` screen or `thorondor doctor` | [Configuration checks](specification/configurator/configuration-checks.md) | `thorondor_cli/state.py`, `thorondor_cli/tui/screens/validate.py`, `thorondor_cli/app.py` | `thorondor_cli/tests/test_tui_state.py` |
| Change what a save writes to `.env` | [Settings files](specification/configurator/settings-files.md) | `thorondor_cli/envfile.py`, `thorondor_cli/state.py`, `thorondor_cli/secret.py`, `thorondor_cli/tui/screens/search_settings.py` | `thorondor_cli/tests/test_envfile.py`, `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_secret.py` |
| Change a model mode or the model download | [Model modes](specification/configurator/model-modes.md), [Model download](specification/configurator/model-download.md) | `thorondor_cli/state.py`, `thorondor_cli/models.py`, `thorondor_cli/tui/screens/model_mode.py` | `thorondor_cli/tests/test_models.py`, `thorondor_cli/tests/test_tui_forms.py`, `thorondor_cli/tests/test_tui_state.py` |
| Change the `Endpoints` screen, the connection test or the host overlay | [Endpoints and host overlay](specification/configurator/endpoints-and-host-overlay.md) | `thorondor_cli/tui/screens/endpoint_form.py`, `thorondor_cli/probe.py`, `thorondor_cli/state.py` | `thorondor_cli/tests/test_probe.py`, `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_tui_forms.py` |
| Change the deployment that the dashboard runs | [Deployment from the dashboard](specification/configurator/stack-deployment.md) | `thorondor_cli/deploy.py`, `thorondor_cli/tui/screens/deploy.py` | `thorondor_cli/tests/test_deploy.py` |
| Change what is written for an agent client | [Agent client wiring](specification/configurator/agent-client-wiring.md) | `thorondor_cli/harness/`, `thorondor_cli/tui/screens/harness.py` | `thorondor_cli/tests/test_harness.py`, `thorondor_cli/tests/test_tui_forms.py` |

## docs/specification/README.md

The row of the capability list needs no change. In the journey "A person starts the stack and connects an agent", step 1 can link `[Model download](configurator/model-download.md)` and step 3 can link `[Agent client wiring](configurator/agent-client-wiring.md)` instead of the capability page.

## docs/specification/implementation.md

No change: the 17 rows of the configurator exist and no path is new.

## docs/specification/references.md

| Question | Material |
|---|---|
| What does `thorondor uninstall` delete? | [Installation and removal](configurator/installation-and-removal.md#remove) |
| Which images does an installation without a checkout run? | [Managed project](configurator/managed-project.md#images) |
| Which model mode is active, and why? | [Model modes](configurator/model-modes.md) |
| Which file of an agent client does the dashboard change? | [Agent client wiring](configurator/agent-client-wiring.md#entries) |

## docs/adr/README.md

Group `## Configurator`:

- [A managed project runs published images](0700-managed-project-runs-published-images.md)
- [The command writes only the files a managed project lacks](0701-write-only-absent-project-files.md)
- [A generated overlay gives the chunker egress only for an external embedding server](0702-generated-overlay-for-external-embedding-servers.md)
- [The mode is read from the endpoints](0703-read-the-mode-from-the-endpoints.md)
- [A save merges, completes and restricts the environment files](0704-merge-complete-and-restrict-environment-files.md)
- [The dashboard keeps no unsaved state](0705-dashboard-keeps-no-unsaved-state.md)
- [A save generates a service secret only when it is blank](0706-generate-a-service-secret-only-when-blank.md)
- [The connection test sends real model requests](0707-connection-test-sends-real-model-requests.md)
- [Model files are pinned by revision and checksum and never overwritten](0708-pin-model-files-and-never-overwrite-them.md)
- [Choosing llama.cpp downloads the missing models](0709-choosing-llamacpp-downloads-the-missing-models.md)
- [The dashboard uses a menu and arrow keys, without letter shortcuts](0710-menu-and-arrow-keys-without-letter-shortcuts.md)
- [Uninstall deletes the Compose volumes](0711-uninstall-deletes-the-compose-volumes.md)
- [The install scripts install the command with uv from the Git repository](0712-install-with-uv-from-the-git-repository.md)
- [Wire MCP preselects the stdio command](0713-wire-mcp-preselects-the-stdio-command.md)
- [The command package does not import the orchestrator](0714-command-package-does-not-import-the-orchestrator.md)
- [A deployment waits for the process and then runs one live search](0715-wait-for-the-process-then-run-one-live-search.md)

## docs/specification/stories.md

| Feature | Capability | Contract |
|---|---|---|
| Install and project folder | [Configurator](configurator/README.md) | [Install and project folder](configurator/stories/install-and-project.md) |
| Dashboard | [Configurator](configurator/README.md) | [Dashboard](configurator/stories/dashboard.md) |
| Models | [Configurator](configurator/README.md) | [Models](configurator/stories/models.md) |
| Settings | [Configurator](configurator/README.md) | [Settings](configurator/stories/settings.md) |
| Deploy | [Configurator](configurator/README.md) | [Deploy](configurator/stories/deploy.md) |
| Agent clients | [Configurator](configurator/README.md) | [Agent clients](configurator/stories/agent-clients.md) |
