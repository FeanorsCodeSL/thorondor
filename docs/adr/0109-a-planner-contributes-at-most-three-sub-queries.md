# A planner contributes at most three sub-queries

The planner's answer comes from a language model, and each sub-query becomes a request to SearXNG, whose engines limit the rate. An unbounded answer would let a misbehaving model, or one steered by the query, multiply those requests. The planner is therefore treated as untrusted input: its client keeps three sub-queries at most, the number its prompt asks for, and the pipeline applies `MAX_SUBQUERIES` and `MAX_INTERNAL_FANOUT` on top.

Governs [Search](../specification/search/README.md), [Query planning](../specification/search/query-planning.md), `orchestrator/clients/planner.py` and `orchestrator/pipeline.py`.
