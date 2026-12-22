# Path filters are globs, not regular expressions

A caller can include and exclude paths of a site. The filters are globs with a limited number and length. Regular expressions from the caller were rejected because a pathological pattern could use up the deadline of the request.

Governs [Site crawl](../specification/site-crawl/README.md), [Crawl scope](../specification/site-crawl/crawl-scope.md) and `orchestrator/crawl_policy.py`.
