# Stale pages are returned only on request

A page past its fresh time can be returned at once and refreshed afterwards, or refreshed first. The refresh comes first unless the caller sets `stale_while_revalidate`, and then only inside a limited window and never for a watch. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/fetch_pipeline.py`.
