# The page cache is opt-in and serves only known-URL fetches

Storing pages helps to compare a page with its earlier version, but it keeps copies of what was read. The cache is off until the operator turns it on, stores raw HTML only with a second switch, and serves only known-URL fetches; search, site map and site crawl stay live. Persistence needs the explicit consent of the operator, and search is not persistent by default.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md), `orchestrator/page_cache.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/pipeline.py` and `orchestrator/pipeline_seams.py`.
