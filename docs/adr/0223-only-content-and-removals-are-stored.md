# Only content and removals are stored

A fetch can end in a bot check, a refusal or a timeout. The cache stores a page with content, and a `404` or `410` as a removal record; every other outcome leaves the stored page as it is. A challenge page is not content and must not replace it, while a removal record keeps the move from `200` to `404` observable.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md), [Change detection](../specification/page-fetch/change-detection.md) and `orchestrator/fetch_pipeline.py`.
