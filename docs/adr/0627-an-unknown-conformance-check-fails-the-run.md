# An unknown conformance check fails the run

Each check of a mixed scenario is listed by its exact name as a gate or as informational, a wildcard is refused, and a check that the profile does not list makes the run fail. A warning of a gate check does not fail the run, while a warning of an informational check fails it unless the profile gives a rationale. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP conformance](../specification/agent-interface/mcp-conformance.md#how-a-run-is-judged), `orchestrator/mcp_conformance_profile.py` and `tools/mcp-conformance/profile.json`.
