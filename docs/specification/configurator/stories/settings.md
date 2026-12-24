# Settings
[Configurator](../README.md) · [User stories](../../stories.md)

What happens to your settings when you use your own model servers and when Thorondor writes its settings file, `.env`. The behavior is described in [Endpoints and host overlay](../endpoints-and-host-overlay.md) and [Settings files](../settings-files.md). [Dashboard](dashboard.md) holds the story that opens the `Endpoints` and `Search/crawl` screens.

## User Stories

### Use my own model servers

#### SET-01 — Leave the Endpoints screen without a change

**Story.** As a person who only wants to look, I want to leave the `Endpoints` screen without saving, so that my settings stay as they are.

- **AC1:** Given that the `Endpoints` screen is open, when I press `Esc`, then I am back on the home screen and `.env` is exactly as it was.

#### SET-02 — Use a model server on this computer

**Story.** As a person who already runs model servers on this computer, I want to give their addresses as I know them, so that I do not have to learn how Docker reaches my computer.

- **AC1:** Given model servers at `localhost` or `127.0.0.1`, when Thorondor prepares the settings, then it writes `host.docker.internal` in their place, the name by which a container reaches this computer, and keeps the port.
- **AC2:** Given a BYO embedding or reranker endpoint rewritten to `host.docker.internal`, when Thorondor saves the settings, then it also writes `docker-compose.host-endpoints.yml` giving `orchestrator` `extra_hosts: ["host.docker.internal:host-gateway"]`.
- **AC3:** Given a host-local BYO endpoint (`host.docker.internal`), when Thorondor chooses its Docker Compose files, then `docker-compose.host-endpoints.yml` is one of them.
- **AC4:** Given remote BYO endpoints (not on `host.docker.internal`) or in-stack model containers, when Thorondor chooses its Docker Compose files, then it adds no host overlay.

### Keep my settings file in order

#### SET-03 — Keep what I set by hand

**Story.** As a person who edits `.env` by hand, I want Thorondor to change only what it has to, so that I do not lose my own values.

- **AC1:** Given a `.env` with a secret and with another setting that the save does not touch, when Thorondor writes the file, then both keep their value.
- **AC2:** Given a value with spaces and a `#`, when Thorondor writes it and reads it again, then the value is the same.
- **AC3:** Given a key for the page reader (`CRAWL4AI_API_KEY`), when Thorondor prepares the settings, then it keeps that key instead of making a new one.

#### SET-04 — Get a complete settings file

**Story.** As a person who sets Thorondor up, I want it to fill in every setting that it needs, so that it does not fail later because one is missing.

- **AC1:** Given only the addresses and names of my model servers, when Thorondor saves the settings, then `.env` holds every setting of the template.
- **AC2:** Given that the two internal secrets are blank, when Thorondor prepares the settings, then it fills in both.
- **AC3:** Given Linux or macOS, when Thorondor writes a new settings file, then only my user account can read it.

## Test contract

The tests of `SET-02` to `SET-04` call the functions behind the `Save` buttons. No test presses `Save` or `Test connection`, and the test of `SET-01` types nothing before `Esc`.

| Story | Criterion | Test |
|---|---|---|
| SET-01 | AC1 | `test_endpoint_form_cancel_does_not_write_env` in `thorondor_cli/tests/test_tui_forms.py` |
| SET-02 | AC1 | `test_build_env_values_is_complete_and_rewrites_host_endpoint` in `thorondor_cli/tests/test_tui_state.py` |
| SET-02 | AC2 | `test_persist_byo_writes_complete_env_and_host_overlay` in `thorondor_cli/tests/test_tui_state.py` |
| SET-02 | AC3, AC4 | `test_compose_overlays_only_for_host_local_byo_endpoints` and `test_persist_remote_byo_omits_host_overlay` in `thorondor_cli/tests/test_tui_state.py` |
| SET-03 | AC1, AC2 | `test_write_env_preserves_existing_secret_and_quotes_values` in `thorondor_cli/tests/test_envfile.py` |
| SET-03 | AC3 | `test_build_env_values_preserves_existing_crawl4ai_api_key` in `thorondor_cli/tests/test_tui_state.py` |
| SET-04 | AC1 | `test_persist_byo_writes_complete_env_and_host_overlay` in `thorondor_cli/tests/test_tui_state.py` |
| SET-04 | AC2 | `test_build_env_values_is_complete_and_rewrites_host_endpoint` in `thorondor_cli/tests/test_tui_state.py` |
| SET-04 | AC3 | `test_missing_file_created_at_0600` in `thorondor_cli/tests/test_envfile.py`, which checks the file mode on POSIX systems only |
