# Search does not retry a failed stage

Discovery, page reading, chunking and reranking can each fail for a moment. The orchestrator makes one attempt and reports the result in `stats` or as an error. When discovery finds too few URLs, it asks engines that did not get the question yet, which repeats no request to an engine ([0142](0142-requests-are-spaced-and-refusals-start-growing-rests.md)). The one exception is a batch of segments, which the chunking service sends a second time after a momentary failure of the embedding server ([0424](0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)). An agent can ask again with a better query, while automatic retries would multiply the load on search engines, target sites and model servers during an outage.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md), `orchestrator/pipeline.py` and `orchestrator/clients/`.
