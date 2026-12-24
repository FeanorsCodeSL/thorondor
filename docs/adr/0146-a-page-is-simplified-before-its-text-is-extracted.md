# A page is simplified before its text is extracted

trafilatura lost or changed much of the code on documentation sites: it drops `figure` elements and boxes whose class looks like a toolbar, and it breaks up code whose words are colored one by one. On 84 documentation pages read on 2026-12-23, 48% of 3,338 code blocks had the lines that a browser shows. The orchestrator now takes each code block out before the extraction, leaves a marker in its place and writes the block back afterwards, and 99% have the right lines, at about 40% more computing time. The marker is as long as the code, up to 1,000 characters, because trafilatura judges a part of a page by the length of its text.

Turning each block into plain text and leaving it in the page was tried first and rejected: 78% were right, because trafilatura writes a block in a list behind the text before it and drops the sections around some blocks. A marker that is missing from the result shows which section was dropped, so the page is read once more without the names of that section. The other names stay, because they keep menus and offers out.

Code inside a sentence had a defect of its own: words that are marked in it, such as the placeholder in `zfs rollback snapshot`, arrived behind the sentence or not at all. It is therefore made plain text first. Joining its lines without looking at where it stands was tried and rejected, because `geeksforgeeks.org` and `kotlinlang.org` put whole programs into such an element.

Two more defects showed on these pages. The text for browsers without scripts was read as content, so it is removed. A chapter with the ID `content` was taken for all of RFC 9110 and 1% of it arrived, so a result that holds less than a quarter of the running text leads to a second attempt with the whole body as one article. With a limit of one half, that attempt added menus and offers to shops and news pages.

trafilatura's option `deduplicate` was on and is removed with its variable `MARKDOWN_EXTRACTOR_DEDUPLICATE`. It remembers paragraphs for the life of the process: from the fourth reading a page lost about a third of its text without a sign. Clearing that memory before each page was rejected, because a page may repeat a paragraph on purpose.

Crawl4AI's own Markdown holds nearly all code blocks, but also the menus of the page, so it stays the last resort.

Governs [Search](../specification/search/README.md), [Cleaning and deduplication](../specification/search/cleaning-and-deduplication.md), [Page fetch](../specification/page-fetch/README.md), `orchestrator/page_html.py` and `orchestrator/markdown_cleaner.py`.
