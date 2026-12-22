# Chunks without a score get a floor score

A reranker can answer for only part of the chunks, because a batch fails or because the server returns only its best results. Dropping the others silently would let the reranker, and not the token budget, decide how much evidence the caller gets, and a failed reranker would return more than a working one. The client therefore returns every chunk it received: one without a score gets the lowest score minus `1.0`, and `stats.reranker_floor_filled` says so.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md) and `orchestrator/clients/reranker_client.py`.
