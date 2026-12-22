# Relevance is judged against the original query

A search can send several sub-queries to SearXNG. They are a device to find pages, not what the caller asked. URL selection, the pre-filter and the reranker therefore all compare with the original query.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md), [Query planning](../specification/search/query-planning.md) and `orchestrator/pipeline.py`.
