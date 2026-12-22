# An empty search is a successful response with a reason

A search can end without a passage although every dependency answered. It then returns a successful response with a code in `stats.reason` instead of an opaque error, so an agent can decide whether to change the query and ask again. The codes tell the stages apart, because "the web had nothing" and "the domain filter excluded everything" need different answers.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md), `orchestrator/pipeline.py` and `orchestrator/models.py`.
