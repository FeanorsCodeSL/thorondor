# An unreachable robots snapshot lasts at most 60 seconds

A robots snapshot is kept for `ROBOTS_CACHE_TTL_S`, which can be a whole day. A snapshot that refuses its origin because the file was unreachable is kept for at most 60 seconds, a constant of the code. The reason for this choice was not recorded.

Governs [Site crawl](../specification/site-crawl/README.md), [Robots policy](../specification/site-crawl/robots-policy.md) and `orchestrator/robots_policy.py`.
