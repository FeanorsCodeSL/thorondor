# trafilatura cleans pages before chunking

Crawl4AI returns a page with its menus, footers and other repeated parts. The orchestrator runs trafilatura over the page's HTML before it splits the text, falls back to Crawl4AI's Markdown when that gives nothing, and holds no rule for a single site. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Cleaning and deduplication](../specification/search/cleaning-and-deduplication.md) and `orchestrator/markdown_cleaner.py`.
