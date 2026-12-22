# An unsupported capability is an outcome

A request can ask for something the extractor or the page does not offer, such as text from a PDF without the `pdf` capability. The URL then ends as `unsupported_capability`. Returning the page without the requested part was rejected, because requested behavior must not be dropped silently.

Governs [Page fetch](../specification/page-fetch/README.md), [Capabilities and content limits](../specification/page-fetch/capabilities-and-content-limits.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md), `orchestrator/fetch_pipeline.py` and `orchestrator/clients/crawl4ai_client.py`.
