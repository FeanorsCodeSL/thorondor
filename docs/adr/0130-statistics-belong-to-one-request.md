# Statistics belong to one request

The clients of the pipeline are shared by all searches of the process. The reranker client held its counters in its own fields, where searches that ran at the same time overwrote each other's numbers. Every stage therefore returns its counters in the result of the call, and `SearchStats` is created per request.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md), `orchestrator/pipeline.py` and `orchestrator/clients/reranker_client.py`.
