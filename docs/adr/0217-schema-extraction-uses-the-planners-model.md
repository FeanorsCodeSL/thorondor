# Schema extraction uses the planner's model

Query planning already has an optional language model, set with `LLM_ENDPOINT`, `LLM_MODEL` and `LLM_API_KEY`. Schema extraction uses the same three settings through its own client and adds none. Without them only `json_schema` is unavailable. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Schema extraction](../specification/page-fetch/schema-extraction.md), `orchestrator/clients/structured_extractor.py` and `orchestrator/pipeline_seams.py`.
