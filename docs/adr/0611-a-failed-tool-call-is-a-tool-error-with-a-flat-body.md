# A failed tool call is a tool error with a flat body

A known tool can fail because of a limit, a deadline or a dependency. The status, route, dependency and retry time stay in the structured result with `isError` set, instead of becoming a protocol exception. A JSON-RPC error is left for an unknown tool, a protocol fault or a defect, and a defect is answered without details. The body is flat, with `error` and `status_code` at the top level, while REST nests its error under `detail`. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Errors and status codes](../specification/agent-interface/errors-and-status-codes.md), [MCP tools](../specification/agent-interface/mcp-tools.md), `orchestrator/mcp_server.py` and `thorondor_mcp.py`.
