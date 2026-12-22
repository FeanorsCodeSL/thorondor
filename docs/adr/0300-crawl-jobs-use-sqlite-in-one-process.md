# Crawl jobs use SQLite with one process, one worker and one replica

A crawl job has to outlive the request that created it and a restart of the orchestrator, so its state needs a store. Jobs are kept in a SQLite file that one orchestrator process owns, and one worker in that process runs them, one at a time. This reuses the local persistence that the page cache already had. Redis and a separate queue service were rejected until a measured workload needs them; a reference project having one was not accepted as a reason.

Governs [Site crawl](../specification/site-crawl/README.md), [Job storage and recovery](../specification/site-crawl/job-storage-and-recovery.md), `orchestrator/crawl_job_store.py` and `orchestrator/crawl_jobs.py`.
