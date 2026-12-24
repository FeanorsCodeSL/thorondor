# trafilatura cleans pages before chunking

Crawl4AI returns a page with its menus, footers and other repeated parts. The orchestrator always runs trafilatura over the page's HTML before it splits the text, falls back to Crawl4AI's Markdown when that gives nothing, and holds no rule for a single site. Selecting the cleaner through a `MARKDOWN_EXTRACTOR` setting was rejected because trafilatura is the only supported cleaner.

Governs [Search](../specification/search/README.md), [Cleaning and deduplication](../specification/search/cleaning-and-deduplication.md), `orchestrator/markdown_cleaner.py` and `orchestrator/pipeline_seams.py`.
