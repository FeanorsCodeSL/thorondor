# The legacy MCP handshake is served

Beside requests of revision `2026-07-28`, `/mcp` answers the older `initialize` handshake, which a wire test checks with protocol version `2025-11-25`. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md#legacy-handshake) and `orchestrator/mcp_server.py`.
