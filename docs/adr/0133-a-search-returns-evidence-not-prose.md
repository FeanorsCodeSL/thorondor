# A search returns evidence, not prose

A search service can return an answer that a model wrote, or the evidence itself. Thorondor returns quoted passages with citations, and no stage writes a summary or an answer; the only chat model a search can call is the planner's. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md), `orchestrator/pipeline.py` and `orchestrator/assembly.py`.
