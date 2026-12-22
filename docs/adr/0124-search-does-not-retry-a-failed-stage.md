# Search does not retry a failed stage

Discovery, page reading, chunking and reranking can each fail for a moment. The orchestrator makes one attempt and reports the result in `stats` or as an error. An agent can ask again with a better query, while automatic retries would multiply the load on search engines, target sites and model servers during an outage.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md), `orchestrator/pipeline.py` and `orchestrator/clients/`.
