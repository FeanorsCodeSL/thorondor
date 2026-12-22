# Crawl jobs are offered over REST only

Search, fetch, map and crawl have a REST route and an MCP tool each. Crawl jobs have REST routes only: creation, status, results and cancellation. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md) and `orchestrator/crawl_jobs.py`.
