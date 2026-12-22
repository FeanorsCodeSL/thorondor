# One refresh per cache key

Several requests can ask for the same page at the same time. Refreshes of one key run one after another inside the process, and a request that waited uses the result of the refresh before it instead of fetching again. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md), `orchestrator/page_cache.py` and `orchestrator/fetch_pipeline.py`.
