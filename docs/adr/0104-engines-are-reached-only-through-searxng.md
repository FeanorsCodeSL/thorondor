# Search engines are reached only through SearXNG

A search service can call each engine through its own adapter, with a circuit breaker and a latency figure per engine. Thorondor has neither: SearXNG owns the calls to the engines, and its response holds no latency per engine. Thorondor reports what it can measure or read, which is the latency of each sub-query, the results each engine contributed and the failures SearXNG names. Direct adapters were rejected because the calls belong to SearXNG, and a latency per engine because it would be invented.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `orchestrator/clients/searxng_client.py` and `orchestrator/discovery_stage.py`.
