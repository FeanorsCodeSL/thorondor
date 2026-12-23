# A page is simplified before its text is extracted

trafilatura lost or changed much of the code on documentation sites: it drops `figure` elements and boxes whose class looks like a toolbar, and it breaks up code whose words are colored one by one. On 222 real pages saved on 2026-12-23, 1,470 of 2,766 code blocks arrived with every line intact. The orchestrator now turns each code block into plain text first, and 2,696 arrive intact, at about a quarter more computing time. Two more defects showed on these pages. The text for browsers without scripts was read as content, so it is removed. A chapter with the ID `content` was taken for all of RFC 9110 and 1% of it arrived, so a result that holds less than a quarter of the running text leads to a second attempt with the whole body as one article. With a limit of one half, that attempt added menus and offers to shops and news pages.

trafilatura's option `deduplicate` was on and is removed with its variable `MARKDOWN_EXTRACTOR_DEDUPLICATE`. It remembers paragraphs for the life of the process: from the fourth reading a page lost about a third of its text without a sign. Clearing that memory before each page was rejected, because a page may repeat a paragraph on purpose.

Crawl4AI's own Markdown holds nearly all code blocks, but also the menus of the page, so it stays the last resort.

Governs [Search](../specification/search/README.md), [Cleaning and deduplication](../specification/search/cleaning-and-deduplication.md), [Page fetch](../specification/page-fetch/README.md), `orchestrator/page_html.py` and `orchestrator/markdown_cleaner.py`.
