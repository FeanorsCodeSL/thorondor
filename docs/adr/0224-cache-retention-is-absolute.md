# Cache retention is absolute

A stored page could live as long as somebody reads it. Its deletion time is set when it is fetched and no read extends it; a background task deletes it at that time even when nobody asks for it. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md), `orchestrator/page_cache.py` and `orchestrator/fetch_pipeline.py`.
