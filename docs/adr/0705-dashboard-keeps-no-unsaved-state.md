# The dashboard keeps no unsaved state

A screen that saves writes the files at once, and the dashboard then reads them again before it shows anything. `Esc` discards what a person typed. The reason is that the dashboard must always show what is on disk, so there is no state in which the home screen and the files differ.

Governs [Configurator](../specification/configurator/README.md), [Dashboard](../specification/configurator/dashboard.md) and `thorondor_cli/tui/`.
