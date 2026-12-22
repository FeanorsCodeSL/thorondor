# Wire MCP preselects the stdio command

An agent client can reach Thorondor in two ways: it starts the installed command `thorondor-mcp`, or it calls the `/mcp` address of the running stack. The `Wire MCP` screen offers both and starts with the command selected, because the plan made the installed command the default route and the HTTP address the alternative. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Agent client wiring](../specification/configurator/agent-client-wiring.md), `thorondor_cli/tui/screens/harness.py` and `thorondor_cli/harness/`.
