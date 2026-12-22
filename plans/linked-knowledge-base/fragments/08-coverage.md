# Coverage of the configurator

Lines are those of `c831736`. "Corrected" means that the target page states what the code does where the passage did not. A passage that several capabilities share is listed with the part that this ticket took.

## Legacy passages

| Legacy passage | Treatment | Target page or reason |
|---|---|---|
| `README.md:44` | moved | [Configurator](../../../docs/specification/configurator/README.md); the proxy command belongs to [Agent interface](../../../docs/specification/agent-interface/README.md) |
| `README.md:48` | moved | The part `install.*`: [Installation and removal](../../../docs/specification/configurator/installation-and-removal.md) |
| `README.md:68-84` | moved | [Installation and removal](../../../docs/specification/configurator/installation-and-removal.md) and [Managed project](../../../docs/specification/configurator/managed-project.md), corrected: `doctor` and `download-models` create the folder too. The one-line command itself is dropped, because the spec offers no start route with it |
| `README.md:86-87` | moved | [Settings files](../../../docs/specification/configurator/settings-files.md), [Endpoints and host overlay](../../../docs/specification/configurator/endpoints-and-host-overlay.md) and [Deployment from the dashboard](../../../docs/specification/configurator/stack-deployment.md) |
| `README.md:88-93` | moved | [Dashboard](../../../docs/specification/configurator/dashboard.md), corrected: the component table is read from the files, not live; the comparison with another product is dropped |
| `README.md:95-104` | moved | The `Surface` table of [Configurator](../../../docs/specification/configurator/README.md) and the topics it links, corrected for `Mode` |
| `README.md:106-111` | moved | [Model download](../../../docs/specification/configurator/model-download.md), corrected: the button works in every mode; what the deploy scripts do is linked to [Deployment](../../../docs/specification/deployment/README.md) |
| `README.md:113-116` | moved | `doctor`: [Configuration checks](../../../docs/specification/configurator/configuration-checks.md). The proxy command and `/mcp`: linked to [Agent interface](../../../docs/specification/agent-interface/README.md) |
| `README.md:118-120` | moved | [Installation and removal](../../../docs/specification/configurator/installation-and-removal.md), corrected: the Compose volumes are deleted, with `--keep-tool` too |
| `README.md:122-126` | moved | [Endpoints and host overlay](../../../docs/specification/configurator/endpoints-and-host-overlay.md) |
| `README.md:579-584` | linked | [Agent interface](../../../docs/specification/agent-interface/README.md); the value that wiring writes is in [Agent client wiring](../../../docs/specification/configurator/agent-client-wiring.md) |
| `README.md:812-813` | moved | The part about a managed project: [Managed project](../../../docs/specification/configurator/managed-project.md), under Limits |
| `README.md:852` | linked | [Deployment](../../../docs/specification/deployment/README.md); that a save fills a blank key is in [Settings files](../../../docs/specification/configurator/settings-files.md) |
| `README.md:905-906` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the deploy script |
| `README.md:908` | moved | [Model download](../../../docs/specification/configurator/model-download.md); the advice about provenance is dropped |
| `AGENTS.md:74-77` | moved | The part about the packaged copies: [Managed project](../../../docs/specification/configurator/managed-project.md), corrected: the release guard does not compare the two `docker-compose.yml` files |
| `docs/architecture/deployment.md:35` | moved | The part about the dashboard: [Model modes](../../../docs/specification/configurator/model-modes.md) and [Model download](../../../docs/specification/configurator/model-download.md). The scripts belong to [Deployment](../../../docs/specification/deployment/README.md) |
| `docs/architecture/deployment.md:155-157` | linked | [Deployment](../../../docs/specification/deployment/README.md); the part of the configurator is in [Settings files](../../../docs/specification/configurator/settings-files.md) |
| `docs/architecture/deployment.md:185-196` | moved | [Installation and removal](../../../docs/specification/configurator/installation-and-removal.md) and [Managed project](../../../docs/specification/configurator/managed-project.md) |
| `docs/architecture/deployment.md:196-200` | moved | [Dashboard](../../../docs/specification/configurator/dashboard.md), corrected: gold on black, and the table is not live; the comparison with another product is dropped |
| `docs/architecture/deployment.md:202-211` | moved | The `Surface` table of [Configurator](../../../docs/specification/configurator/README.md) |
| `docs/architecture/deployment.md:213-215` | moved | [Dashboard](../../../docs/specification/configurator/dashboard.md) and [Settings files](../../../docs/specification/configurator/settings-files.md), corrected: `Wire MCP` writes no environment file, and mode `0600` is best effort |
| `docs/architecture/deployment.md:217-219` | moved | [Configuration checks](../../../docs/specification/configurator/configuration-checks.md) and [Installation and removal](../../../docs/specification/configurator/installation-and-removal.md), corrected as `README.md:118-120` |
| `docs/architecture/deployment.md:219-225` | linked | [Agent interface](../../../docs/specification/agent-interface/README.md) |
| `docs/architecture/deployment.md:252-267` | moved | [Endpoints and host overlay](../../../docs/specification/configurator/endpoints-and-host-overlay.md) |
| `docs/architecture/deployment.md:269-270` | linked | [Deployment](../../../docs/specification/deployment/README.md) |
| `docs/architecture/deployment.md:376-388` | moved | The missing part, that a new version of the command changes no file of a managed project: [Managed project](../../../docs/specification/configurator/managed-project.md). The rest belongs to ticket 09 |
| `docs/architecture/dependencies.md:84` | moved | [Model download](../../../docs/specification/configurator/model-download.md) |
| `docs/architecture/dependencies.md:86-91` | moved | File names and sources: [Model download](../../../docs/specification/configurator/model-download.md). Revisions and checksums stay in `thorondor_cli/models.py`, which the page names. Licenses and sizes belong to [Deployment](../../../docs/specification/deployment/README.md) |
| `docs/architecture/dependencies.md:95` | moved | [Model download](../../../docs/specification/configurator/model-download.md) |
| `docs/architecture/configuration-reference.md:232` | linked | [Deployment](../../../docs/specification/deployment/README.md); the part of the configurator is in [Settings files](../../../docs/specification/configurator/settings-files.md) |
| `docs/architecture/configuration-reference.md:253-261` | moved | The part about a managed project, which takes its images from `.env`: [Managed project](../../../docs/specification/configurator/managed-project.md). The rest belongs to ticket 09 |

The passages of the old pages about the command's test suite (`AGENTS.md:65`, `CONTRIBUTING.md:30`) belong to ticket 10.

## Decision candidates of `research/thorondor-cli.md`

| Candidate | Record, or reason for none |
|---|---|
| The CLI deploys a managed folder from packaged, image-only Compose files | [0700](../../../docs/adr/0700-managed-project-runs-published-images.md) |
| A generated host-endpoints overlay gives the chunker egress only for an external embedding server | [0702](../../../docs/adr/0702-generated-overlay-for-external-embedding-servers.md) |
| The deploy and smoke scripts stay beside the dashboard | Shared decision of ticket 09 |
| `thorondor-mcp` is a thin proxy over the REST routes | Shared decision of ticket 07 |
| The CLI must not import `orchestrator/` | [0714](../../../docs/adr/0714-command-package-does-not-import-the-orchestrator.md), for the whole package; it also explains `thorondor_cli/mcp_proxy.py` of ticket 07 |
| The proxy duplicates the tool signatures, and tests keep them equal | Ticket 07 owns `thorondor_cli/mcp_proxy.py` |
| Contracts shared by the image and the CLI live in two root modules | Shared decision of ticket 07 |
| The dashboard mirrors a sibling interface, with no footer and no letter shortcuts | [0710](../../../docs/adr/0710-menu-and-arrow-keys-without-letter-shortcuts.md) |
| The dashboard keeps no unsaved state | [0705](../../../docs/adr/0705-dashboard-keeps-no-unsaved-state.md) |
| Env writes merge, contain every template key and use mode `0600` | [0704](../../../docs/adr/0704-merge-complete-and-restrict-environment-files.md); that every key is explicit is a shared decision of ticket 09 |
| Secrets are generated only when blank | [0706](../../../docs/adr/0706-generate-a-service-secret-only-when-blank.md), for the dashboard |
| The reranker probe makes a real rerank request | [0707](../../../docs/adr/0707-connection-test-sends-real-model-requests.md) |
| Model sources are pinned by revision and SHA-256, and an existing file is never overwritten | [0708](../../../docs/adr/0708-pin-model-files-and-never-overwrite-them.md) |
| Choosing llama.cpp downloads the missing models | [0709](../../../docs/adr/0709-choosing-llamacpp-downloads-the-missing-models.md) |
| Uninstall deletes the Compose volumes | [0711](../../../docs/adr/0711-uninstall-deletes-the-compose-volumes.md) |
| The deployment polls a local-only `/health` | [0715](../../../docs/adr/0715-wait-for-the-process-then-run-one-live-search.md), for the deployment; that `/health` reports only its own process is a shared decision of ticket 07 |
| `web_fetch` is annotated as not read-only, with private cache hints of zero lifetime | Ticket 07 owns `thorondor_mcp.py` and `thorondor_cli/mcp_proxy.py` |
| The CLI installs with `uv` from the Git repository | [0712](../../../docs/adr/0712-install-with-uv-from-the-git-repository.md) |

## Decisions found in the code and the deleted plans

| Decision | Record |
|---|---|
| The command writes only the files a managed project lacks (`thorondor_cli/project.py:78-88`) | [0701](../../../docs/adr/0701-write-only-absent-project-files.md) |
| The mode is read from the endpoints (`thorondor_cli/state.py:127-134`) | [0703](../../../docs/adr/0703-read-the-mode-from-the-endpoints.md) |
| `Wire MCP` preselects the stdio command (plan of the installer, lines 20-23) | [0713](../../../docs/adr/0713-wire-mcp-preselects-the-stdio-command.md) |
