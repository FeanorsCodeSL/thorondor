# The job store caps its records and its concurrent operations

Every job leaves a record until it expires, and every job request uses the database. The store refuses a new job when it holds `CRAWL_JOB_MAX_RECORDS` records, and at most `CRAWL_JOB_MAX_INFLIGHT_REQUESTS` job requests run at the same time. An external review of the first version asked for both limits, in line with the rule that every expensive operation has limits on its items and its concurrency.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md), `orchestrator/crawl_jobs.py` and `orchestrator/crawl_job_store.py`.
