# Managed project
[Configurator](README.md) · [System specification](../README.md)

A managed project is a folder that the `thorondor` command creates and fills with everything Docker Compose needs, so that no checkout is required. This page owns how the command selects its project folder, which files it writes there and which images they select. Read it before you change `thorondor_cli/project.py`, `thorondor_cli/assets/` or `thorondor_cli/templates/`.

## Selection

| Given | Project folder |
|---|---|
| `--project-dir PATH` or `--project-dir=PATH`, anywhere among the arguments | `PATH` |
| No option, `THORONDOR_HOME` set | The value of `THORONDOR_HOME` |
| Neither | `~/.thorondor` |

`~` is expanded and the path is made absolute. `thorondor`, `thorondor doctor` and `thorondor download-models` open the folder with `resolve_project_dir`:

1. The default folder, or the one `THORONDOR_HOME` names, is created when it is absent and completed with the files it lacks. A path that exists and is not a folder is an error.
2. A folder named with `--project-dir` is treated the same way when it does not exist, is empty or holds the marker `.thorondor-managed`.
3. Any other folder named with `--project-dir` must hold `docker-compose.yml`, `docker-compose.llamacpp.yml` and `searxng/settings.yml`. The command then works on it as it is and adds nothing, which is how it runs on a checkout. When one is missing, the command prints the missing paths and exits `1`.

`thorondor uninstall` does not open the folder this way; [Installation and removal](installation-and-removal.md#remove) states what it does.

## Files

| File in the project | Written from |
|---|---|
| `docker-compose.yml` | `thorondor_cli/assets/docker-compose.yml` |
| `docker-compose.llamacpp.yml` | `thorondor_cli/assets/docker-compose.llamacpp.yml` |
| `searxng/settings.yml`, `searxng/limiter.toml` | `thorondor_cli/assets/searxng/` |
| `.env` | `thorondor_cli/templates/env.example` |
| `.env.llamacpp` | `thorondor_cli/templates/env.llamacpp.example` |
| `.env.production` | `thorondor_cli/templates/env.production.example`; only `thorondor uninstall` passes it to Docker Compose |
| `.thorondor-managed` | JSON ownership manifest (`{"version": 2, "managed_files": [...]}`) listing sorted POSIX relative paths of files Thorondor created |

- The command writes a file only when it is absent, and records only files it created in `.thorondor-managed`. A new version of the command therefore changes no file of an existing project, its image tags included, and pre-existing files stay outside the ownership manifest. To take over a packaged file, delete the copy in the project and start the command again.
- Other screens and subcommands add `.env`, `.env.llamacpp`, `docker-compose.host-endpoints.yml` ([Endpoints and host overlay](endpoints-and-host-overlay.md)) and downloaded GGUF files under `models/` ([Model download](model-download.md)); `record_managed_file` adds each newly created file to an existing version-2 manifest while leaving pre-existing files, unmanaged checkouts and legacy markers untouched.
- `read_managed_manifest`, `verify_managed_paths` and `remove_managed_project` validate every manifest entry as a normalized POSIX relative path inside the project root and refuse symlinks, junctions, directories and escaping paths.

## Images

The packaged `docker-compose.yml` has no `build:` block: every service takes its image from a variable of `.env`. The template selects:

| Variable | Image |
|---|---|
| `THORONDOR_ORCHESTRATOR_IMAGE` | `ghcr.io/feanorscodesl/thorondor-orchestrator:0.1.0` |
| `THORONDOR_CHUNKER_IMAGE` | `ghcr.io/feanorscodesl/thorondor-chunker:0.1.0` |
| `THORONDOR_EGRESS_PROXY_IMAGE` | `ghcr.io/feanorscodesl/thorondor-egress-proxy:0.1.0` |
| `THORONDOR_SEARXNG_IMAGE`, `THORONDOR_CRAWL4AI_IMAGE`, `THORONDOR_TEI_IMAGE` | Upstream images, each pinned by digest |

A deployment of the project then waits until `GET /health` answers `200` with `status` `ok`: see [Deployment from the dashboard](stack-deployment.md). The images and their release are described in [Deployment](../deployment/README.md).

## Packaged copies

`thorondor_cli/templates/`, the packaged `docker-compose.llamacpp.yml` and `thorondor_cli/assets/searxng/` are copies of the files at the repository root. The release guard fails when a copy differs, when the packaged `docker-compose.yml` holds a `build:` block, or when its rendered networks break the egress rules of the crawler. It does not compare the packaged `docker-compose.yml` with the one at the root, so change both by hand.

## Limits

- The folder that `THORONDOR_HOME` names may already hold other files. The command adds only missing packaged files, records only files it created in `.thorondor-managed`, and `thorondor uninstall` deletes only those manifest-recorded files while preserving pre-existing and unrelated files.
- The packaged `docker-compose.yml` does not pass `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` to the orchestrator. A value in the `.env` of a managed project has no effect, and the orchestrator applies its defaults.

## Decision

- [A managed project runs published images](../../adr/0700-managed-project-runs-published-images.md)
- [The command writes only the files a managed project lacks](../../adr/0701-write-only-absent-project-files.md)
- [`thorondor-mcp` is a REST proxy with shared contracts](../../adr/0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md), which also keeps the package free of `orchestrator/`
