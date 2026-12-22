# Crawl4AI Markdown replaces empty cleaned text

The Markdown cleaner sometimes extracts nothing from the HTML of a page that has text. The Markdown that Crawl4AI already returned is then used, and the page counts as `extraction_empty` only when that is empty too. The text is already at hand, so no page is called empty because of the cleaner alone.

Governs [Page fetch](../specification/page-fetch/README.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md), `orchestrator/fetch_pipeline.py` and `orchestrator/markdown_cleaner.py`.
