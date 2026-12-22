# Dashboard
[Configurator](../README.md) · [User stories](../../stories.md)

What you can see and do on the home screen that opens when you run `thorondor`. The behavior is described in [Dashboard](../dashboard.md) and [Configuration checks](../configuration-checks.md); every key is in the [Surface table](../README.md#keys).

## User Stories

### See the state of the project

#### DSH-01 — See the whole setup at a glance

**Story.** As a person who runs Thorondor, I want one screen that shows how it is set up, so that I do not have to open the settings files.

- **AC1:** Given a project that runs its models in Docker (`bundled-models`), when I open the dashboard, then I see that mode and a table with a row for each part: `searxng`, `crawl4ai`, `chunker`, `embedding`, `reranker` and `llm planner`.
- **AC2:** Given a small terminal of 80 columns and 24 lines, when I open the dashboard, then its heading still shows `Search Stack Configurator`.
- **AC3:** Given any project, when I open the dashboard, then the frame shows the name `thorondor` and a hint on how to navigate, and the two panels are titled `Actions` and `Stack`.

#### DSH-02 — Know what is missing

**Story.** As a person who sets Thorondor up, I want the dashboard to tell me what is missing, so that I can put it right before I start it.

- **AC1:** Given a project without a `.env` file, when I open the dashboard, then the status area says that `.env` is missing and names a screen to go to.
- **AC2:** Given a project set to llama.cpp with a model file missing, when I open the dashboard, then the status area says that model files are not downloaded and names the missing file.
- **AC3:** Given a `.env` with a port that is not a number and with settings left out, when Thorondor checks the project, then it finds the wrong port and the missing settings and reports a problem.
- **AC4:** Given any project, when I open the dashboard, then it lists the agent clients it can connect: `claude-code`, `codex` and `opencode`.

### Move around

#### DSH-03 — Use the dashboard without a mouse

**Story.** As a person at a terminal, I want to move with the arrow keys only, so that I need neither a mouse nor a list of shortcuts.

- **AC1:** Given that the dashboard has just opened, when I press `Down` and then `Up`, then the highlight moves from the first action to the second and back.
- **AC2:** Given that the menu has the focus, when I press `Right`, then the table has it, and when I press `Left`, then the menu has it again.
- **AC3:** Given the home screen, when I press the letters `m`, `e`, `s`, `v`, `d`, `w` or `q`, then I stay on the home screen, because letters are no shortcuts.

#### DSH-04 — Open a screen from the menu

**Story.** As a person who runs Thorondor, I want every task in one menu, so that I find it without knowing its name.

- **AC1:** Given a complete project folder, when I open the dashboard, then the menu lists `Mode`, `Endpoints`, `Search/crawl`, `Validate`, `Deploy`, `Wire MCP`, `Refresh state` and `Quit`, in this order.
- **AC2:** Given that menu, when I move to one of the first six actions and press `Enter`, then its screen opens.
- **AC3:** Given that menu, when I move to `Quit` and press `Enter`, then the dashboard closes.
- **AC4:** Given a project folder whose `docker-compose.yml` is missing, when I open the dashboard, then the menu offers only `Wire MCP` and `Quit`.

#### DSH-05 — See a change without a restart

**Story.** As a person who also edits files by hand, I want to refresh the dashboard, so that it shows my change without a restart.

- **AC1:** Given that the dashboard says `.env` is missing and the file has been created since, when I choose `Refresh state`, then the message is gone.

## Test contract

Every test named here is in `thorondor_cli/tests/test_tui_dashboard.py`, except the one for `DSH-02` AC3. They run the real dashboard with Textual's test driver.

| Story | Criterion | Test |
|---|---|---|
| DSH-01 | AC1 | `test_dashboard_renders_brand_and_components_for_configured_project` |
| DSH-01 | AC2 | `test_dashboard_compact_brand_keeps_marks_on_narrow_terminal` |
| DSH-01 | AC3 | `test_dashboard_brand_uses_thorondor_outer_title_and_subtitle` |
| DSH-02 | AC1, AC4 | `test_dashboard_shows_issues_for_unconfigured_project` |
| DSH-02 | AC2 | `test_dashboard_surfaces_missing_gguf_in_issues_for_llamacpp` |
| DSH-02 | AC3 | `test_load_draft_tolerates_missing_partial_and_malformed_env` in `thorondor_cli/tests/test_tui_state.py`, which calls `load_draft` and `compute_issues` without a screen |
| DSH-03 | AC1 | `test_dashboard_action_menu_has_initial_focus_and_arrow_keys_move` |
| DSH-03 | AC2 | `test_dashboard_right_then_left_toggles_focus_between_components_and_actions` |
| DSH-03 | AC3 | `test_dashboard_no_footer_or_letter_shortcut_bindings` |
| DSH-04 | AC1 | `test_dashboard_action_menu_lists_thorondor_screens` |
| DSH-04 | AC2 | `test_dashboard_enter_on_highlighted_mode_opens_model_mode`, `test_dashboard_enter_on_endpoints_opens_endpoint_form`, `test_dashboard_enter_on_search_opens_search_settings`, `test_dashboard_enter_on_validate_opens_validate_screen`, `test_dashboard_enter_on_deploy_opens_deploy_screen`, `test_dashboard_enter_on_wire_opens_harness_screen` |
| DSH-04 | AC3 | `test_dashboard_enter_on_quit_exits` |
| DSH-04 | AC4 | `test_dashboard_missing_project_degrades_actions_to_wire_and_quit` |
| DSH-05 | AC1 | `test_dashboard_refresh_action_reloads_state` |
