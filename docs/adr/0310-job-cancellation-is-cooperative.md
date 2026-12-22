# Job cancellation is cooperative

A running job can be cancelled while a page request is in progress. The cancellation is stored, the crawl stops admitting work at its next check, a request already sent may finish under the deadline of the attempt, and the job takes one terminal state. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl jobs](../specification/site-crawl/crawl-jobs.md), `orchestrator/crawl_jobs.py` and `orchestrator/site_pipeline.py`.
