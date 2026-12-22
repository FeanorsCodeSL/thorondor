# Engine failures are not an empty result

SearXNG answers `200` with an empty list when its engines are suspended or blocked. Reading that as an ordinary empty search reported a provider failure as if the web held no information. The client therefore reads `unresponsive_engines`, and the pipeline reports `stats.discovery_status` as `degraded` when results remain and as `unavailable`, with the reason `search_provider_unavailable`, when none do. `no_results_from_discovery` is kept for a search that no failure affected.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `orchestrator/discovery_stage.py` and `orchestrator/clients/searxng_client.py`.
