# Whitespace around MCP headers is ignored

The middleware removes spaces and tabs around the value of every header whose name starts with `mcp-` before the MCP SDK compares it with the envelope. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md) and `orchestrator/app.py`.
