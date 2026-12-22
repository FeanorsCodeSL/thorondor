# Structured requests bypass the page cache

Structured values point to a range in the HTML of the page, and the page cache stores no HTML unless the operator allows it. A request with a structured format is always fetched live and is not stored, so that a stored page without the addressed source cannot produce structured evidence. Change detection, stale reads and watches need the cache, so they do not work on such a request.

Governs [Page fetch](../specification/page-fetch/README.md), [Structured formats](../specification/page-fetch/structured-formats.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/fetch_pipeline.py`.
