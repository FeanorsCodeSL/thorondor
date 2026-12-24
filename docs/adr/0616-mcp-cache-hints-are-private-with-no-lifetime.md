# MCP cache hints are private with no lifetime

Every MCP method that can carry a cache hint answers with `ttlMs` `0` and `cacheScope` `private`, in the orchestrator and in the proxy. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md#other-primitives-and-cache-hints), `orchestrator/mcp_server.py` and `thorondor_cli/mcp_proxy.py`.
