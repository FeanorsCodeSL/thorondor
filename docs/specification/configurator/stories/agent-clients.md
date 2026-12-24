# Agent clients
[Configurator](../README.md) · [User stories](../../stories.md)

What you can do to connect an agent to Thorondor. Agents call tools through a protocol named MCP, and each agent client keeps a list of MCP servers in a file in your home folder. The `Wire MCP` screen adds Thorondor to that list. The behavior is described in [Agent client wiring](../agent-client-wiring.md).

## User Stories

### Connect a client

#### WIR-01 — Connect Claude Code

**Story.** As a person who uses Claude Code, I want the dashboard to add Thorondor to its settings, so that I do not have to edit the file.

- **AC1:** Given the `Wire MCP` screen, when I select `claude-code` and press `Apply`, then `.claude.json` in my home folder holds an entry that starts the command `thorondor-mcp` and tells it where Thorondor runs.
- **AC2:** Given a `.claude.json` that already lists another MCP server, when Thorondor adds its entry, then the other server is still there.

#### WIR-02 — Connect Codex over HTTP

**Story.** As a person who uses Codex, I want to choose the web address of Thorondor instead of a command, so that Codex talks to the running service directly.

- **AC1:** Given the `Wire MCP` screen, when I select `codex` and the delivery `http` and press `Apply`, then `.codex/config.toml` in my home folder holds the address `http://localhost:8080/mcp`.
- **AC2:** Given that Codex is already connected with the command, when Thorondor connects it over HTTP, then the file holds one entry for Thorondor, with the HTTP address.

#### WIR-03 — Connect OpenCode

**Story.** As a person who uses OpenCode, I want Thorondor to write an entry for it, so that I do not have to know its format.

- **AC1:** Given that OpenCode has no settings file, when Thorondor connects it, then `.config/opencode/opencode.json` in my home folder holds an entry of type `local` that starts the command `thorondor-mcp`.

#### WIR-04 — Leave without connecting

**Story.** As a person who opened the screen by mistake, I want to go back with one key, so that I can continue on the dashboard.

- **AC1:** Given that the `Wire MCP` screen is open, when I press `Esc`, then I am back on the home screen.

### Use the command a client starts

#### WIR-05 — Get the same tools through the command

**Story.** As a person whose agent starts `thorondor-mcp`, I want it to offer the same tools as the web address, so that it does not matter which one I choose.

- **AC1:** Given that the command is running, when an agent asks for its tools, then it gets `web_search`, `web_fetch`, `web_map` and `web_crawl`.
- **AC2:** Given the tools of the command and those of the web address, when I compare their descriptions, then they are the same.

#### WIR-06 — Tell the command where Thorondor runs

**Story.** As a person who runs Thorondor at another address, I want to give that address to the command, so that my agent reaches it.

- **AC1:** Given that `THORONDOR_BASE_URL` holds the address of my Thorondor, when the agent searches, then the command sends the search to that address and returns its answer.
- **AC2:** Given that nothing answers at that address, when the agent searches, then it gets the error `thorondor_unreachable`.

## Test contract

The tests of `WIR-01` to `WIR-04` use a temporary home folder and start no agent client. `WIR-05` and `WIR-06` cover the command that [Agent interface](../../agent-interface/README.md) describes.

| Story | Criterion | Test |
|---|---|---|
| WIR-01 | AC1 | `test_harness_screen_apply_wires_claude_code_with_stdio` in `thorondor_cli/tests/test_tui_forms.py` |
| WIR-01 | AC2 | `test_claude_code_wire_preserves_unrelated_entries` in `thorondor_cli/tests/test_harness.py` |
| WIR-02 | AC1 | `test_harness_screen_apply_wires_codex_with_http` in `thorondor_cli/tests/test_tui_forms.py` |
| WIR-02 | AC2 | `test_codex_wire_is_idempotent_and_can_switch_to_http` in `thorondor_cli/tests/test_harness.py` |
| WIR-03 | AC1 | `test_opencode_wire_stdio_shape` in `thorondor_cli/tests/test_harness.py`, which calls the writer and not the screen |
| WIR-04 | AC1 | `test_harness_screen_cancel_pops_back_to_dashboard` in `thorondor_cli/tests/test_tui_forms.py` |
| WIR-05 | AC1 | `test_proxy_modern_stdio_framing_stdout_purity_and_removed_methods` in `thorondor_cli/tests/test_mcp_proxy_wire.py` |
| WIR-05 | AC2 | `test_proxy_tool_descriptors_match_orchestrator` in `thorondor_cli/tests/test_mcp_proxy.py` |
| WIR-06 | AC1 | `test_web_search_forwards_non_none_args` in `thorondor_cli/tests/test_mcp_proxy.py` |
| WIR-06 | AC2 | `test_web_search_returns_structured_error_on_unreachable` in `thorondor_cli/tests/test_mcp_proxy.py` |
