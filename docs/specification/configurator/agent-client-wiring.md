# Agent client wiring
[Configurator](README.md) · [System specification](../README.md)

Wiring writes the MCP entry of Thorondor into the configuration of an agent client on this computer. This page owns the `Wire MCP` screen, the files it changes and the entries it writes. Read it before you change `thorondor_cli/harness/` or `thorondor_cli/tui/screens/harness.py`. It makes no claim about how a client reads its file.

## Entries

The screen offers three clients and two deliveries. `stdio` is preselected.

| Client | File in the home folder | Table or object |
|---|---|---|
| `claude-code` | `.claude.json` | `mcpServers.thorondor` |
| `codex` | `.codex/config.toml` | `mcp_servers.thorondor` |
| `opencode` | `.config/opencode/opencode.json` | `mcp.thorondor` |

| Delivery | Written for `claude-code` and `codex` | Written for `opencode` |
|---|---|---|
| `stdio` | `command` `thorondor-mcp` and `env` with `THORONDOR_BASE_URL` `http://localhost:8080` | `type` `local`, `command` `["thorondor-mcp"]` and `environment` with the same variable |
| `http` | `type` `http` and `url` `http://localhost:8080/mcp` | The same |

The command `thorondor-mcp` and the `/mcp` address are described in [Agent interface](../agent-interface/README.md), with the variables the command reads.

## Flow

`Apply` handles the checked clients in the order of the first table:

1. Copy an existing file to the same name with `.bak` added. A new copy replaces an older one.
2. Replace the entry `thorondor`, or add it. The other content of a JSON file is kept. In the TOML file, the lines from `[mcp_servers.thorondor]` to the next line that starts with `[` are replaced.
3. Create the file and its folder when they do not exist.

The dashboard then reads the state again. When a file cannot be read or written, the error appears on the screen, the clients before it stay written and the clients after it are not handled.

## Detection

A client counts as wired when its file contains the text `thorondor` anywhere. The dashboard shows the result as `yes` or `no`, and the `Wire MCP` screen opens with the wired clients checked.

## Limits

- The address is always `http://localhost:8080`. A project with another `ORCHESTRATOR_PORT` needs the entry edited by hand.
- `Apply` replaces the whole entry of each checked client. A client with an HTTP entry gets a `stdio` entry unless `http` is selected again, and variables added to the entry by hand are lost.
- Clearing a check mark removes no entry. Delete the entry from the file to disconnect a client.
- The entry names `thorondor-mcp` without a path.

## Decision

- [Wire MCP preselects the stdio command](../../adr/0713-wire-mcp-preselects-the-stdio-command.md)
