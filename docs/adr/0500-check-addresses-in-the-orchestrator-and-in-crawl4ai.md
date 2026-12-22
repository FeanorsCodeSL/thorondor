# Check target addresses in the orchestrator as well as in Crawl4AI

A search result, a page link, a sitemap or a robots file can name any URL, including one that points at the host, at another container or at a cloud metadata service. Thorondor therefore decides twice: the orchestrator checks the addresses of a target before it asks Crawl4AI for the page, and Crawl4AI applies a rule of its own when it connects. The two checks are independent, which gives defense in depth.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md) and `orchestrator/url_safety.py`.
