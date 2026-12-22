# A stored page does not skip the policy checks

Address rules and domain lists can change after a page was stored. The URL check runs again on the requested URL and on the stored final URL before a stored page is returned. A cache hit that skipped it would let an old decision override the current policy. Robots rules are not read, because they do not apply to a requested page ([0238](0238-a-requested-page-and-a-site-crawler-have-two-identities.md)).

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/fetch_pipeline.py`.
