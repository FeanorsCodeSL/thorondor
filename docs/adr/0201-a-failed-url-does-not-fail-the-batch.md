# A failed URL does not fail the batch

A meaningful share of page fetches fails in every run: timeouts, bot walls and pages that need JavaScript. Each URL therefore runs in its own task and ends with its own outcome, and when the batch deadline ends, the finished pages are kept and only the running tasks are cancelled. One slow or broken site must not stall a call or discard finished work, which a single gather under one timeout would do.

Governs [Page fetch](../specification/page-fetch/README.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md), [Crawl4AI client](../specification/page-fetch/crawl4ai-client.md), `orchestrator/clients/crawl4ai_client.py` and `orchestrator/fetch_pipeline.py`.
