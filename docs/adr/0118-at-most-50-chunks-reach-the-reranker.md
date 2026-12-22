# At most 50 chunks reach the reranker

The reranker is the stage that decides the latency of a search, and without a limit its load grows with every chunk of every page. The pre-filter therefore passes at most 50 chunks on.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md) and `orchestrator/prefilter.py`.
