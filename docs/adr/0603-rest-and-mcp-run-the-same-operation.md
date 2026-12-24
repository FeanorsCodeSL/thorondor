# REST and MCP run the same operation

The first MCP tool returned only passages and citations and had its own default values, so an agent could not see why a result was empty or degraded, and it got another token budget than a REST caller when the operator changed the defaults. REST and MCP now call one function per operation with one request model and return the complete response model. An argument that an MCP caller leaves out is not sent, so the defaults come from one place. Keeping a smaller MCP result was rejected, because it hides the signals that an agent uses to choose its next step.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP tools](../specification/agent-interface/mcp-tools.md), [REST routes](../specification/agent-interface/rest-routes.md), `orchestrator/app.py` and `orchestrator/mcp_server.py`.
