# The default scope is the origin and directory of the seed's final URL

A seed can redirect to another origin before the crawl starts. The seed is fetched first, and the scope is the origin and directory of its final URL. Parent paths and subdomains need an explicit request field, and crawling links to other sites was deferred. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl scope](../specification/site-crawl/crawl-scope.md), `orchestrator/crawl_policy.py` and `orchestrator/site_pipeline.py`.
