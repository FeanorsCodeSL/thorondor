# Dashboard
[Configurator](README.md) · [System specification](../README.md)

The dashboard is the full-screen terminal interface that `thorondor` opens. This page owns what its home screen shows, when it reads the files again and how the keyboard moves through it. Read it before you change `thorondor_cli/tui/app.py`, `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/tui/screens/navigation.py` or `thorondor_cli/tui/thorondor.tcss`. The [Surface table](README.md#surface) lists every screen and key.

## Home screen

| Area | Content |
|---|---|
| Heading | The product name and, below it, the project folder, whether `.env` is present, the [mode](model-modes.md) and the Compose profile |
| `Actions` | The menu, and below it `yes` or `no` for each agent client ([detection](agent-client-wiring.md#detection)) |
| `Stack` | One row for each of `searxng`, `crawl4ai`, `chunker`, `embedding`, `reranker` and `llm planner`, with endpoint, model, status and notes |
| `Status` | The [open issues](configuration-checks.md), at most four lines and then `+N more`; `✓ ready` when there is none |

- Every value in the `Stack` table comes from the environment files. The dashboard contacts no service, so `configured` does not mean that the service runs.
- The status of `embedding` is `overlay` when the project needs the [host overlay](endpoints-and-host-overlay.md). `host rewritten` in the notes of `embedding` and `reranker` means that at least one of the two addresses names `host.docker.internal`. `llm planner` is `enabled` when `LLM_ENDPOINT` has a value.
- Endpoints and models that do not fit their column are cut and end in `...`.
- When `docker-compose.yml`, `docker-compose.llamacpp.yml` or `searxng/settings.yml` is missing, the menu offers only `Wire MCP` and `Quit`.

## State

The dashboard holds no unsaved change. It reads the environment files and the configuration of the agent clients when it opens, each time a screen closes, and when a person chooses `Refresh state`. A form that saves writes the files first ([Settings files](settings-files.md)) and then returns to the home screen, which reads them again. `Esc` closes a screen and discards what was typed.

## Keyboard

- The menu has the focus when the home screen opens, with the first action highlighted. `Left` and `Right` move the focus between the menu and the table.
- In the other screens, `Up` and `Down` move the focus between the fields and the buttons. While a selection list is open they move inside the list, and `Esc` closes the list first.
- The dashboard registers no letter shortcut and shows no footer. `Ctrl+Q` and `Ctrl+P` come from the Textual library.

## Decision

- [The dashboard keeps no unsaved state](../../adr/0705-dashboard-keeps-no-unsaved-state.md)
- [The dashboard uses a menu and arrow keys, without letter shortcuts](../../adr/0710-menu-and-arrow-keys-without-letter-shortcuts.md)
