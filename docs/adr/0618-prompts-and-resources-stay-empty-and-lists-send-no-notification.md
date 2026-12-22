# Prompts and resources stay empty and lists send no notification

The product is four tools. The empty prompt and resource primitives of the MCP SDK are kept for compatibility, and the server does not announce changes of a list by itself, because a client reads a list again when it needs it. The conformance profile records the missing notifications as intended and does not count them.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md#other-primitives-and-cache-hints), [MCP conformance](../specification/agent-interface/mcp-conformance.md), `orchestrator/mcp_server.py` and `tools/mcp-conformance/profile.json`.
