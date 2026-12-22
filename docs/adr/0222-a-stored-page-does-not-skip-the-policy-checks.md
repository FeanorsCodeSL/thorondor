# A stored page does not skip the policy checks

Address rules, domain lists and robots rules can change after a page was stored. The URL check, the robots rules and the check of the stored final URL run before a stored page is returned. A cache hit that skipped them would let an old decision override the current policy.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/fetch_pipeline.py`.
