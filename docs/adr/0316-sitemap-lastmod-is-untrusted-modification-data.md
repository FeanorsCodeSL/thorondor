# Sitemap `lastmod` is modification data that is not trusted

A sitemap entry can carry a `lastmod` date. It orders the entries and is returned as `modified_at`, marked as untrusted content of the site. Using it as a publication date was rejected, because it is a claim of the site's owner and only about modification.

Governs [Site crawl](../specification/site-crawl/README.md), [Sitemaps](../specification/site-crawl/sitemaps.md), `orchestrator/sitemap_policy.py` and `orchestrator/site_pipeline.py`.
