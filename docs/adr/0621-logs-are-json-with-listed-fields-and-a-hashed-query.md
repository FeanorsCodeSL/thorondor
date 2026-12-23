# Logs are JSON with listed fields and a hashed query

The orchestrator had logged almost nothing about a completed or degraded search, and nothing guaranteed that credentials, queries or page text would stay out of the log. It writes one JSON line per search with counters, the reason and the duration, and one per request to the search sources with their names and its start, each with a hash in place of the query. The formatter copies only listed fields, and URLs in its own lines lose their credentials, query and fragment. Logging the raw query or page text was rejected as an exposure of private data.

Governs [Agent interface](../specification/agent-interface/README.md), [Logging and request IDs](../specification/agent-interface/logging-and-request-ids.md), `orchestrator/observability.py`, `orchestrator/pipeline.py` and `orchestrator/discovery_stage.py`.
