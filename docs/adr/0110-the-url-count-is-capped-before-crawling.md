# The URL count is capped before crawling

Reading pages in a browser is the most expensive stage of a search. URL selection therefore keeps at most `max_urls` URLs before the first page is fetched, and the full list of discovered URLs is never crawled.

Governs [Search](../specification/search/README.md), [URL selection](../specification/search/url-selection.md), `orchestrator/selection.py` and `orchestrator/pipeline.py`.
