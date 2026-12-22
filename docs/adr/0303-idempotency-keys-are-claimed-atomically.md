# An idempotency key is claimed atomically with a request fingerprint

A caller that repeats a create request must not start a second job. The key, its scope and a fingerprint of the request are claimed in one database transaction: an identical request gets the existing job, and another request with the same key is a conflict. The design rejected check-then-insert, the flow it had found in a reference project and listed as an anti-pattern, because two simultaneous submissions of one request must give one job.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md) and `orchestrator/crawl_job_store.py`.
