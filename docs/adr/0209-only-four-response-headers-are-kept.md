# Only four response headers are kept

Target sites answer with headers that can hold cookies or other private values. Only `content-type`, `etag`, `last-modified` and `retry-after` are kept from a page, so that no arbitrary header crosses the trust boundary into a response, the cache or a log.

Governs [Page fetch](../specification/page-fetch/README.md), [Capabilities and content limits](../specification/page-fetch/capabilities-and-content-limits.md), `orchestrator/clients/crawl4ai_client.py` and `orchestrator/fetch_pipeline.py`.
