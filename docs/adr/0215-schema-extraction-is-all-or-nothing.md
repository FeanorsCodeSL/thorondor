# Schema extraction is all or nothing

Some values of a model answer can pass the checks while others fail. One failure of the schema, the evidence or the response size removes the whole object, and the caller gets only the list of failures. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Schema extraction](../specification/page-fetch/schema-extraction.md), `orchestrator/schema_extraction.py` and `orchestrator/fetch_pipeline.py`.
