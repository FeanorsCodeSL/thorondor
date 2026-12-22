# Discovery and chunking failures fail the call, reranking failures do not

Each dependency of a search can be down. Without the chunking service there are no passages. Without SearXNG there are no URLs, unless the [browser backup](0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md) brings some. When nothing is left to return, the call fails with the name of the dependency. The reranker only decides the order, so its failure leaves usable passages: they keep the order of the pre-filter and `stats.reranked` is `false`.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md) and `orchestrator/pipeline.py`.
