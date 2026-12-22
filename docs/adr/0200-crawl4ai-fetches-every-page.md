# Crawl4AI fetches every page

A page can be read through a browser service or with a plain HTTP request from the orchestrator, which would be cheaper for static pages. Every page, robots file and sitemap is fetched through Crawl4AI. A direct static HTTP route was rejected before any speed comparison, because no available connector gave connect-time DNS pinning, redirect validation, byte limits, the crawler identity and cancellation together, so the route would have widened the trust boundary toward target sites.

Governs [Page fetch](../specification/page-fetch/README.md), [Crawl4AI client](../specification/page-fetch/crawl4ai-client.md) and `orchestrator/clients/crawl4ai_client.py`.
