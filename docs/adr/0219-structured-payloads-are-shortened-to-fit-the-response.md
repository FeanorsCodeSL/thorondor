# Structured payloads are shortened to fit the response

Source references make structured output much larger than the page. Each result gets an equal share of the response limit, and the largest structured payload of a result that exceeds its share loses items from its end, with the count of what was left out. Markdown and raw HTML are left as they are. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Structured formats](../specification/page-fetch/structured-formats.md), [Capabilities and content limits](../specification/page-fetch/capabilities-and-content-limits.md) and `orchestrator/fetch_pipeline.py`.
