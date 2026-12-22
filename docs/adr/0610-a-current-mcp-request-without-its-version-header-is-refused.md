# A current MCP request without its version header is refused

`/mcp` serves requests of revision `2026-07-28`, which name their version in the envelope and in a header, and the older handshake, which has neither. A request with the version in `_meta` and without the header `MCP-Protocol-Version` is refused in the middleware as a header mismatch. Passing it on was rejected, because it would silently be treated as a legacy request.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md#legacy-handshake) and `orchestrator/app.py`.
