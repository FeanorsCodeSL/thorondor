# The query planner is optional and passes the query through by default

Splitting a query into several searches needs a language model, which many operators do not run. The planner is therefore an optional step: without `LLM_ENDPOINT` and `LLM_MODEL` the identity planner returns the query itself, and a planner that fails has the same effect. The service then needs no language model at all to answer a search.

Governs [Search](../specification/search/README.md), [Query planning](../specification/search/query-planning.md), `orchestrator/clients/planner.py`, `orchestrator/pipeline.py` and `orchestrator/pipeline_seams.py`.
