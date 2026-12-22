# Crawl jobs and their raw HTML are stored only when the operator opts in

Thorondor stores no fetched content by default, and a crawl job writes requests and page results to disk. Jobs are therefore disabled until the operator sets `CRAWL_JOBS_ENABLED`, and a job that asks for raw HTML is refused until the operator also sets `CRAWL_JOB_RAW_HTML_ENABLED`. The rule is that a cache, job storage and raw HTML each need an explicit decision of the operator, so that the default stays live and without persistence.

Governs [Site crawl](../specification/site-crawl/README.md), [Job storage and recovery](../specification/site-crawl/job-storage-and-recovery.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md) and `orchestrator/crawl_jobs.py`.
