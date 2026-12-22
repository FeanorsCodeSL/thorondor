# One configured crawler identity

Sites need to know who reads them. The operator configures one user agent with a contact URL, and every page request to Crawl4AI carries it. The identity is honest attribution; rotating identities or impersonating a browser was rejected for that reason.

Governs [Page fetch](../specification/page-fetch/README.md), [Crawl4AI client](../specification/page-fetch/crawl4ai-client.md) and `orchestrator/clients/crawl4ai_client.py`.
