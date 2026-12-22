# A search continues with the pages it can read

A meaningful share of page fetches fails on every search, through timeouts, bot walls or pages that need a script. A failed page is therefore recorded and left out, and the search continues with the others. Only when no page is left does it end empty, with the reason `all_crawls_failed`.

Governs [Search](../specification/search/README.md), [Degraded modes](../specification/search/degraded-modes.md) and `orchestrator/pipeline.py`.
