# Discovery combines sitemaps and links, and search is optional

A sitemap can miss pages that are linked, and links can miss pages that only the sitemap names. A map and a crawl use both by default, and a search for the pages of the site is an option of the request. In a benchmark on a fixture site, sitemaps alone and links alone each found 60% of the relevant pages, both together found 80%, and adding search found all of them at the cost of one more request. The benchmark did not justify a change of ordinary search.

An address that the crawl scope refuses gets its record after the last page was fetched. Recorded at once, such addresses used up `max_discovered_urls`: the sitemap of `nginx.org` lists every page with `http`, and a map of its documentation over `https` ended at the first page.

After a third of the time of an operation no further sitemap is started. Without that limit, a crawl of a part of `kubernetes.io`, whose index lists 17 slow sitemaps, reached its deadline of 120 seconds and returned nothing.

Governs [Site crawl](../specification/site-crawl/README.md), [Site map](../specification/site-crawl/site-map.md), [Sitemaps](../specification/site-crawl/sitemaps.md) and `orchestrator/site_pipeline.py`.
