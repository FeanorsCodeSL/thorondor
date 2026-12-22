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

`thorondor uninstall` acts on the folder of `--project-dir`, or on the [default project folder](managed-project.md#selection). It asks for no confirmation.

1. **Containers and volumes.** When `docker` is on `PATH` and the folder holds `docker-compose.yml`, it runs, inside the folder, `docker compose --env-file .env -f docker-compose.yml down --volumes --remove-orphans`, with `--env-file .env.production` added when that file exists. This deletes the containers, the networks and the volumes of the Compose project `thorondor`. The volume `thorondor-page-cache` holds the page cache and the crawl jobs. When `docker` or the file is missing, it prints that it skipped the shutdown and goes on.
2. **Project folder.** When the folder holds `.thorondor-managed`, it deletes the folder with everything in it: the environment files with their secrets, the downloaded models and any file a person put there. Without the marker it stops with exit code `1`.
3. **Command.** With `--keep-tool` it stops here with exit code `0`. Otherwise it runs `uv tool uninstall thorondor`, which removes both commands. When `uv` is not on `PATH` it says so and exits `0`; when `uv` fails it exits `1`.

## Limits

- Step 1 runs before step 2 checks the marker. In a folder that the command did not create, a checkout included, step 1 deletes the containers and the volumes, and step 2 then refuses to delete the files.
- `docker-compose.yml` in the repository and the packaged copy both name the Compose project `thorondor`, so step 1 acts on whichever of the two stacks runs. `COMPOSE_PROJECT_NAME` selects another Compose project.
- A failed shutdown does not stop the removal: the command prints the error of Docker Compose and continues with step 2.
- The shutdown passes no profile and no overlay, only `docker-compose.yml`.
- `--keep-tool` keeps the command only. The volumes and the project folder are deleted all the same.
- The entries that [Wire MCP](agent-client-wiring.md) wrote stay in the configuration of the agent clients.

## Decision

- [The install scripts install the command with uv from the Git repository](../../adr/0712-install-with-uv-from-the-git-repository.md)
- [Uninstall deletes the Compose volumes](../../adr/0711-uninstall-deletes-the-compose-volumes.md)
