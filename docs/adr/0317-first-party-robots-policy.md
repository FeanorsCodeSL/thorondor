# The robots policy is first-party and refuses an unreachable origin

A map or crawl has to honor `robots.txt`. Thorondor implements RFC 9309 itself, allows an origin whose robots request ends with a 4xx status and refuses one whose robots request ends with a 5xx status, without an answer or with an answer that could not be read. Copying the parsers of the reference projects was rejected, because they were incomplete and allowed the crawl when the file could not be read. The policy applies to every map and crawl, because robots rules must not be weakened to reach more pages.

Governs [Site crawl](../specification/site-crawl/README.md), [Robots policy](../specification/site-crawl/robots-policy.md), `orchestrator/robots_policy.py` and `orchestrator/site_pipeline.py`.
