# The MCP Python SDK 2 serves the protocol

The orchestrator and the proxy use version 2 of the official MCP Python SDK, pinned exactly, for the protocol, the transports and the schemas of the tools. The step from version 1 was treated as a separate major migration. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP protocol](../specification/agent-interface/mcp-protocol.md), `orchestrator/requirements.txt`, `pyproject.toml`, `orchestrator/mcp_server.py` and `thorondor_cli/mcp_proxy.py`.
