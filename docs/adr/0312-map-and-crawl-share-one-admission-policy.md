# Map and crawl share one admission policy

A URL can enter a traversal as the seed, from a sitemap, from a link, from a search result or as the target of a redirect. Map, crawl and crawl jobs use one policy for all of them, so that scope, URL safety, robots, deduplication and every limit apply in the same way at each of these points and in a fixed order.

Governs [Site crawl](../specification/site-crawl/README.md), [Site map](../specification/site-crawl/site-map.md), [Crawl scope](../specification/site-crawl/crawl-scope.md), `orchestrator/crawl_policy.py` and `orchestrator/site_pipeline.py`.
