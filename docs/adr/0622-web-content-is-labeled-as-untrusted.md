# Web content is labeled as untrusted

The service returns page text as it is, so an instruction hidden in a page reaches the agent that reads the result. Each passage, page result, URL record and structured value therefore carries `provenance` `external_web` and `trust` `untrusted`, so that a caller can tell web text from its own instructions. Fields were chosen from two proposals; the other was to wrap the text in a delimiter.

Governs [Agent interface](../specification/agent-interface/README.md), [Untrusted content](../specification/agent-interface/untrusted-content.md), `orchestrator/models.py` and `orchestrator/structured_models.py`.
