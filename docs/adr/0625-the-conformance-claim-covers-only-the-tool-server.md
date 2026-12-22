# The conformance claim covers only the tool server

The public conformance suite also tests prompts, resources, sampling and other features that Thorondor does not offer, and many of its scenarios need the tools of a reference server. The claim is limited to the four tools, which are the product, and to the stateless transport. A scenario that needs fixtures is run and its output is kept for inspection, but it never counts, because its result cannot show that Thorondor conforms.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP conformance](../specification/agent-interface/mcp-conformance.md#claim), `tools/mcp-conformance/profile.json` and `orchestrator/mcp_conformance_profile.py`.
