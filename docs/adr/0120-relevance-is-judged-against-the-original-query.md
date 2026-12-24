# Relevance is judged against the original query

A search sends the caller's query directly to discovery without invoking a language model to rewrite or expand it, and URL selection, the pre-filter and the reranker all compare against that original query. Optional LLM query-planner decomposition was rejected because it added external chat-model complexity and extra request fan-out outside core search.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md) and `orchestrator/pipeline.py`.
