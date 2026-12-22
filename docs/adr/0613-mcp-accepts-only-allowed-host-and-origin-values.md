# `/mcp` accepts only allowed Host and Origin values

The MCP endpoint runs with the DNS-rebinding protection of the MCP SDK. The allowed values come from `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`, and the lists in the code hold the loopback names and the service names `thorondor` and `orchestrator`, with any port. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Access](../specification/agent-interface/access.md#host-and-origin-allowlists-of-mcp) and `orchestrator/mcp_server.py`.
