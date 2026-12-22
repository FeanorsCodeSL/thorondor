# The conformance tools are pinned exactly and twice

The conformance runner is an alpha version pinned with its integrity hash, Node is pinned to one version, the packages are installed without their scripts, and `actions/setup-node` is pinned to a commit. The same pins are in the JSON profile and in Python constants, and the profile does not load when they differ. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP conformance](../specification/agent-interface/mcp-conformance.md#change-the-pinned-runner), `tools/mcp-conformance/`, `orchestrator/mcp_conformance_profile.py` and `.github/workflows/release-guard.yml`.
