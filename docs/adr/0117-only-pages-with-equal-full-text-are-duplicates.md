# Only pages with equal full text are duplicates

The same article often appears under several URLs. The search drops a page only when its whole cleaned Markdown equals that of an earlier page, whitespace aside. An earlier rule compared the first 2,000 characters and was rejected, because a shared opening can only suggest a duplicate and the rule discarded pages with different bodies.

Governs [Search](../specification/search/README.md), [Cleaning and deduplication](../specification/search/cleaning-and-deduplication.md) and `orchestrator/content_dedup.py`.
