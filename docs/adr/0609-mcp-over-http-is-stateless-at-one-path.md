# MCP over HTTP is stateless at one path

Thorondor keeps no state between calls, and the MCP SDK recommends stateless HTTP for a server that can have several instances. The MCP server therefore runs with `stateless_http=True` and gives no session. It is served at `/mcp` exactly, with the inner path set to `/`, because the default inner path of the SDK had put the endpoint at `/mcp/mcp`, where a client that followed the documentation did not find it.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md), `orchestrator/mcp_server.py` and `orchestrator/app.py`.
