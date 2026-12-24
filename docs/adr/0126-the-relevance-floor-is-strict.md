# The relevance floor is strict and applies only to reranked scores

A reranker also scores chunks that do not answer the query. The pipeline drops each chunk whose score is not greater than `RELEVANCE_SCORE_FLOOR`, even when none is left, and leaves the scores of the position fallback alone. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md) and `orchestrator/pipeline.py`.
