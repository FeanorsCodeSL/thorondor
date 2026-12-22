# A page the chunker refuses is skipped

The orchestrator sends the pages to the chunking service one request each. A 4xx answer concerns one page, so it does not mean that the service is down, and failing the whole search for it was rejected. The client leaves the page out and continues. When the service refuses every page, no evidence is left, and the client reports a dependency failure instead of an empty result.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md) and `orchestrator/clients/chunker_client.py`.
