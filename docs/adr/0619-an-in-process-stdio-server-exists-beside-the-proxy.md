# An in-process stdio server exists beside the proxy

The design of the MCP server asked for the HTTP endpoint and for a stdio transport for local agents, both from the module that defines the tools. `main()` in `orchestrator/mcp_server.py` is that transport: it starts a runtime of its own and serves the same four tools. `thorondor-mcp` came later as the route for a machine without the pipeline. The reason for keeping both was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Stdio routes](../specification/agent-interface/stdio-routes.md#in-process-server) and `orchestrator/mcp_server.py`.
