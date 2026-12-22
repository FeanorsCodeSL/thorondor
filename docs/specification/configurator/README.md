# Configurator
[System specification](../README.md)

What a person does with the `thorondor` command and its dashboard. Read this page before you change a command, a screen, the managed project or the wiring of agent clients. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the `thorondor` command, its dashboard, the managed project folder, the model download, the wiring of agent clients and the install scripts.

## How it behaves

The dashboard edits the environment files of one project folder, downloads model files, runs Docker Compose and writes the MCP entry of an agent client.

## Where to change it

The commands are in `thorondor_cli/app.py`, the screens are in `thorondor_cli/tui/screens/`, and the writers of client configuration are in `thorondor_cli/harness/`.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `thorondor_cli/tests/` tests them.

## Outcomes to preserve

Wiring Claude Code keeps the other MCP servers in its configuration file, which `test_claude_code_wire_preserves_unrelated_entries` in `thorondor_cli/tests/test_harness.py` proves.

## Surface

The commands are `thorondor`, which opens the dashboard, `thorondor doctor`, `thorondor download-models`, `thorondor uninstall` and `thorondor --help`, and the option `--project-dir` selects the project folder.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
