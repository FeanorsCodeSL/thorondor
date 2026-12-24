# Request bounds live on the shared models

The first request model accepted any `max_urls`, `token_budget` and query length, so one request could use unlimited crawl capacity and memory, through REST and through MCP. Each field has its limits on the Pydantic model that both use, so a value outside them is refused with `422` or `invalid_request` before any work starts, and the limits cannot differ between the two.

Governs [Agent interface](../specification/agent-interface/README.md), [Request fields](../specification/agent-interface/request-fields.md), `orchestrator/models.py` and `thorondor_contracts.py`.
