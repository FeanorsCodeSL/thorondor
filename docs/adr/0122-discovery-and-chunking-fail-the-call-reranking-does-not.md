# Discovery and chunking failures fail the call, reranking failures do not

Each dependency of a search can be down. Without SearXNG there are no URLs and without the chunking service no passages, so nothing is left to return and the call fails with the name of the dependency. The reranker only decides the order, so its failure leaves usable passages: they keep the order of the pre-filter and `stats.reranked` is `false`.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md) and `orchestrator/pipeline.py`.
