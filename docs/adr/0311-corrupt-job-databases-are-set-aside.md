# A corrupt job database is set aside and a newer one stops the start

The orchestrator opens the job database when it starts. A corrupt or incompatible file is renamed and replaced by an empty database, so the service starts. A database with a newer schema version is left as it is and stops the start instead. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Job storage and recovery](../specification/site-crawl/job-storage-and-recovery.md) and `orchestrator/crawl_job_store.py`.
