# One request ID follows a request through every service

One search calls SearXNG, the crawler, the embedding endpoint and the reranker, and without a shared value their log lines could not be joined when a call was slow or degraded. The middleware takes `X-Request-ID` from the caller or generates it, the log lines and the outgoing requests carry it, and the response returns it.

Governs [Agent interface](../specification/agent-interface/README.md), [Logging and request IDs](../specification/agent-interface/logging-and-request-ids.md#request-id), `orchestrator/observability.py`, `orchestrator/app.py`, `orchestrator/chunking/embedding_client.py` and `orchestrator/clients/`.
