# The page boundary between a synchronous crawl and a job is advice

A caller can crawl up to 20 pages either inside one request or as a job. Thorondor reports a recommended boundary, `CRAWL_SYNC_MAX_PAGES`, set to 10 pages, and accepts either mode at any size: a job is always the explicit choice of the caller, never an automatic one. A benchmark with 1, 10 and 20 pages showed that both modes keep every result without duplicates, so the boundary is a choice about the product and the life of a job, not a measured limit of a site.

Governs [Site crawl](../specification/site-crawl/README.md), [Bounded crawl](../specification/site-crawl/bounded-crawl.md) and `orchestrator/crawl_jobs.py`.
