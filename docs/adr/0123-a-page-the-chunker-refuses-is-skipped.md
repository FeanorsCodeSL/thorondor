# A page the chunker fails on is skipped

The orchestrator chunks the pages of a search concurrently inside the process. A failure on one page does not mean every page is unusable, so failing the whole search for a single broken page was rejected. `InProcessSemanticChunker` leaves the failed page out and continues with the remaining pages. When every page fails and no evidence is left, it reports `ChunkerUnavailable` instead of an empty result.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md) and `orchestrator/chunking/service.py`.
