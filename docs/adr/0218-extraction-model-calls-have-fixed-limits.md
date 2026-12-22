# Extraction model calls have fixed limits

A model call can take longer than the rest of a fetch. Each call has a deadline of 20 seconds, the wait for a slot included, and the process runs at most four at once. Both values are constants, not settings. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Schema extraction](../specification/page-fetch/schema-extraction.md), `orchestrator/schema_contract.py` and `orchestrator/clients/structured_extractor.py`.
