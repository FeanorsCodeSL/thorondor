# An oversized response is refused, not cut

`MAX_RESPONSE_BODY_BYTES` limits the REST body and the complete MCP result, including its text copy, its structured copy and the server identity. A result over the limit becomes the error `response_body_too_large`. Cutting it was rejected, because a cut result is invalid structured evidence. The reason for measuring the MCP result with escaped ASCII text was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Request limits](../specification/agent-interface/request-limits.md), [MCP tools](../specification/agent-interface/mcp-tools.md#limits), `orchestrator/app.py`, `orchestrator/mcp_server.py` and `thorondor_mcp.py`.
