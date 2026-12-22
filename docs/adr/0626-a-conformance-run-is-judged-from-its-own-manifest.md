# A conformance run is judged from its own manifest

A folder can hold the output of an earlier run. The runner refuses a folder that is not empty, so that stale output does not count, records each scenario and its result folder in a manifest, and the evaluation reads only what that manifest names. A timeout, a changed claim or version, or a result of another scenario fails the run.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP conformance](../specification/agent-interface/mcp-conformance.md#how-a-run-is-judged), `scripts/run-mcp-conformance.py`, `scripts/evaluate-mcp-conformance.py` and `orchestrator/mcp_conformance_profile.py`.
