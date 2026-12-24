# Deadlines and disconnects cancel the work

A search can start many page requests and model calls. When its deadline expires, or when its caller leaves, the cancellation reaches every pending call and the slot is released. A deadline that only answers early while the work continues was rejected.

Governs [Agent interface](../specification/agent-interface/README.md), [Request limits](../specification/agent-interface/request-limits.md#cancellation), `orchestrator/app.py`, `orchestrator/resource_policy.py` and `thorondor_cli/mcp_proxy.py`.
