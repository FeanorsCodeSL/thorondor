# A refresh fetches the whole page

HTTP lets a client ask whether a page changed by sending its `etag` or `last-modified` value. Thorondor fetches the whole page and compares its text and status, because the network API of Crawl4AI does not accept request headers from its caller. The code sends validators only to an extractor that supports them, and the production extractor does not.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md), [Change detection](../specification/page-fetch/change-detection.md) and `orchestrator/fetch_pipeline.py`.
