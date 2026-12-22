# One resource policy limits every operation

Body sizes, deadlines, process-wide slots and internal fan-out are one shared `ResourcePolicy`, and each of search, fetch, map and crawl has its own slots. Every expensive operation needs limits on items, bytes, time and concurrency, and settings validation, enforcement, the OpenAPI document and the MCP descriptions must read the same definitions. An excess request gets `413`, `429` with `Retry-After`, or `504`. Limits that belong to the process replaced semaphores that each call created for itself. The reason for separate slots per route was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Request limits](../specification/agent-interface/request-limits.md), `orchestrator/resource_policy.py` and `thorondor_contracts.py`.
