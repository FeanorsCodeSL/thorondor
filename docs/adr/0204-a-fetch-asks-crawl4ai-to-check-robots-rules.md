# A fetch asks Crawl4AI to check robots rules

Crawl4AI does not enforce robots rules unless a request asks for it. Every page request sets `check_robots_txt` explicitly, on by default, because crawling politely is a principle of the project. `CRAWL_RESPECT_ROBOTS_TXT` lets an operator turn it off for sites that the operator owns.

Governs [Page fetch](../specification/page-fetch/README.md), [Crawl4AI client](../specification/page-fetch/crawl4ai-client.md), [Page cache](../specification/page-fetch/page-cache.md), `orchestrator/clients/crawl4ai_client.py` and `orchestrator/fetch_pipeline.py`.
