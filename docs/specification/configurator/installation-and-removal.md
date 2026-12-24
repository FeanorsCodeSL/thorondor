# Installation and removal
[Configurator](README.md) · [System specification](../README.md)

This page owns what the install scripts run and what `thorondor uninstall` deletes, step by step. Read it before you change `scripts/install.sh`, `scripts/install.ps1` or `uninstall` in `thorondor_cli/app.py`.

## Install

`scripts/install.sh` and `scripts/install.ps1` do the same:

1. When `uv` is not on `PATH`, download the `uv` installer from `astral.sh` and run it.
2. When `~/.local/bin` exists, put it first on `PATH` for the rest of the script.
3. Run `uv tool install --force git+https://github.com/FeanorsCodeSL/thorondor`.
4. Print the names of both commands and tell the person to run `thorondor` next.

- The Git address names no branch, tag or commit, so the scripts install the default branch.
- `--force` replaces an installed copy of the command. An existing project folder keeps its files: see [Managed project](managed-project.md#files).
- The package declares two commands in `pyproject.toml`: `thorondor` runs `thorondor_cli.app:main`, and `thorondor-mcp` runs `thorondor_cli.mcp_proxy:main`. The package needs Python 3.13 or later.
- The scripts do not check for Docker, which a deployment needs.

## Remove

`thorondor uninstall` acts on the folder of `--project-dir`, or on the [default project folder](managed-project.md#selection). It asks for no confirmation and verifies ownership before touching Docker or deleting any file.

1. **Ownership manifest check.** Before calling Docker, `uninstall` loads `.thorondor-managed` with `read_managed_manifest` and checks each recorded path on disk with `verify_managed_paths`. When the folder is absent, lacks `.thorondor-managed`, holds a legacy unmanifested marker or unsupported manifest version, or contains a symlink, junction, directory or path-escaping entry, `thorondor uninstall` prints the error to `stderr` and exits `1` without calling Docker or deleting any file.
2. **Docker availability and Compose ownership check.** `uninstall` requires `docker` on `PATH` and `docker-compose.yml` inside the project folder. It builds a Compose plan starting with `--env-file .env` and `-f docker-compose.yml`, adding `--env-file .env.production` when `.env.production` exists, `-f docker-compose.host-endpoints.yml` when `docker-compose.host-endpoints.yml` exists, and `-f docker-compose.llamacpp.yml`, `--env-file .env.llamacpp` and `--profile llamacpp-models` when both `docker-compose.llamacpp.yml` and `.env.llamacpp` exist. Inside the project folder it runs `docker compose <plan> ps --all -q`. When any container ID is returned, it runs `docker inspect --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' <ids...>` and compares each container's normalized working directory with the resolved project folder. When `docker` is missing, `docker-compose.yml` is missing, `ps` or `inspect` fails, or any container belongs to another working directory, uninstall exits `1` and leaves all files untouched.
3. **Containers and volumes.** After ownership verification passes, `uninstall` runs `docker compose <plan> down --volumes --remove-orphans` inside the project folder. This deletes the containers, networks and Compose volumes of the project (`thorondor` by default, or the value of `COMPOSE_PROJECT_NAME`); the volume `thorondor-state` holds the discovery state. When `down` exits non-zero, uninstall prints the error to `stderr`, exits `1` and leaves all files untouched.
4. **Managed files.** After shutdown succeeds, `remove_managed_project` re-verifies the manifest and each path, deletes only the files listed in `.thorondor-managed` (refusing symlinks, junctions, directories and escaping paths), deletes `.thorondor-managed`, and removes `searxng/`, `models/`, empty parent directories of removed files and the project folder itself only when empty. Pre-existing files not created by Thorondor and unrelated user files stay intact, and the output confirms the managed files were removed and names any preserved entries.
5. **Command.** With `--keep-tool` it confirms the `thorondor` command was kept and exits `0`. Otherwise it runs `uv tool uninstall thorondor`, removes both commands and confirms the removal. When `uv` is not on `PATH` it says so and exits `0`; when `uv` fails it exits `1`.

## Limits

- Folders holding a legacy `.thorondor-managed` file without a version-2 JSON manifest are refused so uninstall never deletes files whose ownership is unknown; remove such a folder manually after checking its contents.
- Uninstall requires `docker` on `PATH` and a clean Compose inspection before removing files. When another directory owns running or stopped containers of the same Compose project name (`thorondor` by default), set `COMPOSE_PROJECT_NAME` or stop the other stack first.
- `--keep-tool` keeps the command only. The verified Compose volumes and Thorondor-managed files are deleted all the same.
- The entries that [Wire MCP](agent-client-wiring.md) wrote stay in the configuration of the agent clients.

## Decision

- [The install scripts install the command with uv from the Git repository](../../adr/0712-install-with-uv-from-the-git-repository.md)
- [Uninstall deletes the Compose volumes](../../adr/0711-uninstall-deletes-the-compose-volumes.md)
