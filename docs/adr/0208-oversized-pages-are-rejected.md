# Oversized pages are rejected

A page can be larger than the service is willing to keep. The Markdown, HTML and raw HTML of a page are counted together, and a page over `MAX_CONTENT_BYTES` ends as `content_too_large` without any content, instead of being cut to the limit. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Capabilities and content limits](../specification/page-fetch/capabilities-and-content-limits.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md) and `orchestrator/clients/crawl4ai_client.py`.
