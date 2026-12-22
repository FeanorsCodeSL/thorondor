# A crawl that returned a successful page is not retried

A job attempt can end with some pages read and others failed for a passing reason. The worker repeats an attempt that returned only when no page succeeded and the outcome is one that can pass; otherwise the job ends as `partial`. One failed page must not repeat the requests of the whole crawl against the site.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md) and `orchestrator/crawl_jobs.py`.
