# An interrupted job restarts from its seed

A restart can interrupt a running job. The job then crawls again from its seed, and a page whose result is already stored is not stored twice. Resuming from a stored checkpoint of the traversal was rejected. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Job storage and recovery](../specification/site-crawl/job-storage-and-recovery.md), `orchestrator/crawl_job_store.py` and `orchestrator/crawl_jobs.py`.
