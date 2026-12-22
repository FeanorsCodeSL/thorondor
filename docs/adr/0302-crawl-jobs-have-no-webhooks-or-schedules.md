# Crawl jobs have no webhooks and no schedules

A caller learns the state of a job by polling, and creates each job itself. Webhooks were deferred because a long crawl first needs durable state, paginated partial results, expiry, cancellation and restart behavior, and because a webhook target needs the same protection against internal addresses as a crawl target. A scheduler was rejected because a reference project having one is not a reason to add it.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md) and `orchestrator/crawl_jobs.py`.
