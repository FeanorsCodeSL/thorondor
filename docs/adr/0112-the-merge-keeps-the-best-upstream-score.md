# The merge keeps the best upstream score

The same URL can come from several engines and sub-queries. The merge keeps the copy with the highest SearXNG score and gives no bonus for agreement; the contributions are only reported. Reciprocal rank fusion was measured against it on a synthetic fixture, where both reached a mean reciprocal rank of 0.75. It was rejected because that fixture does not model SearXNG's scores and does not justify a change of ranking.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md) and `orchestrator/merge.py`.
