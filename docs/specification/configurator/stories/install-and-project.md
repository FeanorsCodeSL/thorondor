# Install and project folder
[Configurator](../README.md) · [User stories](../../stories.md)

What you can do to install Thorondor, choose the folder it works in, read its help and remove it. The project folder holds your settings and everything Docker needs to run Thorondor. The behavior is described in [Installation and removal](../installation-and-removal.md) and [Managed project](../managed-project.md).

## User Stories

### Install

#### PRJ-01 — Know where the software comes from

**Story.** As a person about to run an install script, I want it to take Thorondor from the project's own repository, so that I know where the software comes from.

- **AC1:** Given the shell script or the PowerShell script, when I read it, then the command that installs Thorondor names `https://github.com/FeanorsCodeSL/thorondor` as the source.
- **AC2:** Given either script, when I read it, then it names the second command it installs, `thorondor-mcp`, and tells me to run `thorondor` next.

### The project folder

#### PRJ-02 — Get a folder that is ready to use

**Story.** As a person who has just installed Thorondor, I want it to prepare its own folder, so that I need no copy of its source code.

- **AC1:** Given that `THORONDOR_HOME` names a folder that does not exist, when Thorondor opens its project, then it creates the folder with the Docker Compose files, the settings of the search engine and a settings file `.env`.
- **AC2:** Given that new folder, when I read its `.env`, then the main Thorondor service is set to run from an image published under `ghcr.io/feanorscodesl`.

#### PRJ-03 — Choose another folder

**Story.** As a person who keeps projects in a place of my own, I want to name the folder Thorondor works in, so that it does not use the default one.

- **AC1:** Given an empty folder, when I name it as the project folder, then Thorondor sets it up as its own, with a `.env` inside.
- **AC2:** Given a folder that holds other files and no Thorondor project, when I name it as the project folder, then Thorondor refuses it with an error.
- **AC3:** Given a project folder, when I run `thorondor download-models --project-dir` with its path, then the model file is saved in the `models` folder inside it.

### Help

#### PRJ-04 — Read what the command can do

**Story.** As a person at a terminal, I want the command to explain itself, so that I can use it without looking for its documentation.

- **AC1:** Given that Thorondor is installed, when I run `thorondor --help`, then I see how to use it, both installed commands, `download-models`, `uninstall` and the default folder `~/.thorondor`.
- **AC2:** Given a word that is not a command, when I run `thorondor` with it, then I read `Unknown subcommand` with that word, and the command ends with exit code `2`.
- **AC3:** Given an extra word after `thorondor download-models`, when I run it, then I read that the argument is unknown, and the command ends with exit code `2`.

### Remove

#### PRJ-05 — Delete the project and keep the command

**Story.** As a person who wants to start again from nothing, I want to delete the project and keep the command, so that I can set Thorondor up again.

- **AC1:** Given a project folder that Thorondor created and Docker on this computer, when I uninstall and choose to keep the command, then Thorondor asks Docker to stop everything and to delete the stored data, and the project folder is gone.
- **AC2:** Given the same removal, when it ends, then I read that the project files were removed and that the `thorondor` command was kept.

## Test contract

The tests call the Python functions behind the commands. `PRJ-05` replaces Docker with a function that records the command, so it proves which command is run, not what Docker deletes.

| Story | Criterion | Test |
|---|---|---|
| PRJ-01 | AC1, AC2 | `test_install_scripts_pin_canonical_repo` in `thorondor_cli/tests/test_app_cli.py`, which reads the text of both scripts and runs neither |
| PRJ-02 | AC1, AC2 | `test_default_resolution_creates_managed_project` in `thorondor_cli/tests/test_project.py` |
| PRJ-03 | AC1 | `test_explicit_empty_project_dir_is_initialized` in `thorondor_cli/tests/test_project.py` |
| PRJ-03 | AC2 | `test_project_validation_rejects_missing_compose` in `thorondor_cli/tests/test_tui_state.py` |
| PRJ-03 | AC3 | `test_download_models_subcommand_fetches_missing_gguf` in `thorondor_cli/tests/test_app_cli.py` |
| PRJ-04 | AC1 | `test_help_prints_both_commands` in `thorondor_cli/tests/test_app_cli.py` |
| PRJ-04 | AC2 | `test_unknown_subcommand_returns_nonzero` in `thorondor_cli/tests/test_app_cli.py` |
| PRJ-04 | AC3 | `test_download_models_subcommand_rejects_unknown_args` in `thorondor_cli/tests/test_app_cli.py` |
| PRJ-05 | AC1, AC2 | `test_uninstall_removes_managed_project_without_removing_tool` in `thorondor_cli/tests/test_app_cli.py`, which calls `uninstall(keep_tool=True)` |
