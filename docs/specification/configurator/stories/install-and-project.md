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

#### PRJ-05 — Delete the managed project safely and keep the command

**Story.** As a person uninstalling Thorondor, I want uninstall to verify ownership of both the project folder and the active Docker deployment before stopping containers or deleting volumes, abort preserving all files if Docker is unavailable or shutdown fails, delete only files Thorondor created, and report what was removed and kept.

- **AC1:** Given an unmanaged directory, a source checkout, or a folder whose `.thorondor-managed` lacks an ownership manifest, when I run `thorondor uninstall`, then Thorondor refuses immediately without calling Docker and exits `1`.
- **AC2:** Given a managed project where Docker is unavailable, where the running Compose project belongs to a different working directory, or where `docker compose down --volumes --remove-orphans` returns non-zero, when I run `thorondor uninstall`, then Thorondor aborts with exit code `1` and leaves all files untouched.
- **AC3:** Given a managed project containing an unrelated user file (or a pre-existing file not created by Thorondor) beside Thorondor's created files and matching Docker ownership, when I run `thorondor uninstall --keep-tool`, then Docker stops the stack (including `llama.cpp` and host overlays when present) and deletes its volumes, only Thorondor-created files are deleted (rejecting symlinks/path escapes), unrelated files remain intact, and the output confirms the managed files were removed and the `thorondor` command was kept.

## Test contract

The tests call the Python functions behind the commands. `PRJ-05` replaces Docker with a stubbed command runner, so it proves which Docker commands run and how uninstall reacts to their results without touching a live Docker daemon.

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
| PRJ-05 | AC1 | `test_uninstall_refuses_unmanaged_directory_and_checkout_without_calling_docker` and `test_uninstall_refuses_legacy_unmanifested_marker_without_calling_docker` in `thorondor_cli/tests/test_app_cli.py`; `test_read_managed_manifest_rejects_legacy_and_malformed_manifests` and `test_read_managed_manifest_rejects_missing_and_symlinked_marker` in `thorondor_cli/tests/test_project.py` |
| PRJ-05 | AC2 | `test_uninstall_aborts_when_docker_is_unavailable_preserving_files`, `test_uninstall_aborts_when_compose_ps_or_inspect_fails_preserving_files`, `test_uninstall_aborts_when_container_working_dir_differs_preserving_files`, and `test_uninstall_aborts_when_compose_down_fails_preserving_files` in `thorondor_cli/tests/test_app_cli.py` |
| PRJ-05 | AC3 | `test_uninstall_removes_managed_project_without_removing_tool`, `test_uninstall_includes_llamacpp_and_host_overlays_and_preserves_unrelated_files`, `test_uninstall_refuses_symlink_escape_without_calling_docker`, and `test_uninstall_full_removes_command_and_prints_confirmation` in `thorondor_cli/tests/test_app_cli.py`; `test_ensure_managed_project_excludes_preexisting_files_and_preserves_them_on_removal`, `test_generated_overlay_and_downloaded_models_are_recorded_while_preexisting_stay_unrecorded`, `test_remove_managed_project_rejects_symlink_file_and_symlink_directory`, and `test_remove_managed_project_prunes_empty_managed_directories` in `thorondor_cli/tests/test_project.py` |
