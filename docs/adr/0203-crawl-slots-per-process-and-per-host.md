# Crawl slots per process and per host

Several URLs of one site, or several requests at once, could hit a site together. The Crawl4AI client holds one set of slots for the whole process and one per host name, shared by every operation, instead of a new limit for each call. Without a limit per host, several URLs put a burst of load on one site, and without a limit for the process the number of concurrent requests has no bound. A URL that gets no slot within a short wait ends as `capacity_unavailable`.

Governs [Page fetch](../specification/page-fetch/README.md), [Crawl4AI client](../specification/page-fetch/crawl4ai-client.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md) and `orchestrator/clients/crawl4ai_client.py`.
