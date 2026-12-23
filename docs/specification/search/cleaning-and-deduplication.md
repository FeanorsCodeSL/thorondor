# Cleaning and deduplication
[Search](README.md) · [System specification](../README.md)

How a fetched page becomes the cleaned Markdown that a search cites, and when two pages count as one. Read this page before you change the extractor, its options or the duplicate rule.

[Page fetch](../page-fetch/README.md) owns how Crawl4AI fetches a page. It uses the same cleaner, `MarkdownCleanerImpl` in `orchestrator/markdown_cleaner.py`.

## Flow

1. `_clean_pages` in `orchestrator/pipeline.py` cleans each fetched page. When the page has HTML, `PageHtml` in `orchestrator/page_html.py` [simplifies](#simplified-html) the page [as the browser rendered it](../page-fetch/crawl4ai-client.md#flow), and `trafilatura.extract` turns the result into Markdown. The [code blocks](#code-blocks) are then written back. A result that holds too little of the page leads to a [second attempt](#second-attempt).
2. When trafilatura fails or returns nothing, or the page has no HTML, the cleaned Markdown is Crawl4AI's Markdown without leading and trailing whitespace.
3. The page keeps Crawl4AI's Markdown as `original_markdown`. A request with `include_raw_markdown` [returns both](response-assembly.md#raw-markdown).
4. `extract_document_metadata` reads the [citation metadata](citation-metadata.md) from the HTML.
5. `content_dedup` in `orchestrator/content_dedup.py` keeps the first of the pages whose whole cleaned Markdown is equal after every run of whitespace becomes one space. The pages are in the order of [URL selection](url-selection.md).
6. Each remaining page gets a `source_id`, counted from 1.
7. `ChunkerClient` in `orchestrator/clients/chunker_client.py` sends each page to `POST /chunk` with `source_type` `ORCHESTRATOR_MARKDOWN`, at most `CHUNK_CONCURRENCY` at a time for the whole process. It cuts a text of more than 200,000 characters, the limit of the service, at the last paragraph break in the second half of that limit, without one at the last white space, and without that at the limit. So a short introduction before one very long block, such as a table, is not all that is kept. [Chunking](../chunking/README.md) owns the split, and [Degraded modes](degraded-modes.md#chunking-service) says what a page without chunks does.

The cleaned Markdown is final here: the comparison of duplicates, evidence offsets, `document_id` and `evidence_id` refer to all of it, also when the text that is sent was cut ([Evidence identity](evidence-identity.md)).

## Simplified HTML

- `noscript` elements are removed. They hold what a browser without scripts would show, such as "JavaScript is disabled", and the page was rendered with scripts.
- A class name with a bracket, a parenthesis or a colon is removed. It describes the look of an element, and trafilatura can mistake a part of it, such as `sidebar`, for the name of a menu.
- An element with `data-as="p"` becomes a paragraph.
- A `code` element outside a `pre` is made plain text on one line, because trafilatura moves the words that are marked inside it, such as a placeholder in a command, behind the sentence or drops them. It is a code block instead when it has `br` elements, or when it has several lines and does not stand in a paragraph with other text. Code with several lines in a table is left as it is, and so is code on one line in a `div` that has no text of its own.
- Each `pre` element is replaced, with the boxes that hold nothing else, by a paragraph with a marker. Its text is kept aside and [written back](#code-blocks) after the extraction. A `figure`, `fieldset` or `label` further out becomes a `div`, because trafilatura drops those elements.

## Code blocks

- Buttons, menus, elements with `aria-hidden="true"` and elements with `user-select: none` in their `style` attribute, such as line numbers, are left out. A part that only a stylesheet makes unselectable stays, for example the `$` before a command on some pages.
- `br`, and each row made of a `div`, `p`, `li` or `tr` element, of an element with `data-line` or of one with a class such as `line`, `code-line` or `code_row`, becomes a line. An element inside a colored word is no row.
- The language comes from `data-language`, `data-lang` or a class that starts with `language-` or `lang-`.
- Each block is written as a fenced block with an empty line around it, also inside a list or a quote and when it has one line. The fence is longer than any run of backticks in the code. Inside a table, the code is written on one line of its cell.
- When a marker is missing from the result, trafilatura dropped the section around it, often because of its name, such as `cookies` or `related-objects`. The page is read again without the class and ID of the elements around the missing blocks, except in reader comments. That result is used when it is longer.
- A page that is nothing but one `pre` element is a text file. Its text is returned without the white space around it and otherwise unchanged.

## Second attempt

trafilatura looks for the main part of a page by class and ID, and can take a small part with a telling name, such as a chapter with the ID `content`, for all of it. The first result is compared with the running text of the page: its text without links, menus, headers, footers, side columns, forms and reader comments. When the running text has at least 2,000 characters and the result less than a quarter of them, the page is read again without classes and IDs, without reader comments, and with the whole body as one article. The second result is used when it is more than twice as long as the first.

## Statistics

| Field | Meaning |
|---|---|
| `stats.pages_cleaned` | Pages that entered the cleaner |
| `stats.markdown_chars_before`, `stats.markdown_chars_after` | Characters of Markdown before and after cleaning |
| `stats.markdown_blocks_dropped` | Non-empty lines of the original Markdown that the cleaned Markdown does not hold |
| `stats.markdown_cleaner_version` | `trafilatura@` and the installed version |
| `stats.pages_after_dedup`, `stats.pages_deduped` | Pages kept, and pages dropped as duplicates |
| `stats.pages_shortened` | Pages whose text was cut before it was sent to the chunking service |

## Limits

- `MARKDOWN_EXTRACTOR` accepts only `trafilatura`; another value stops the orchestrator at startup. The `MARKDOWN_EXTRACTOR_*` variables choose recall, comments and tables. [Deployment](../deployment/README.md) owns their defaults.
- No rule is specific to one site.
- trafilatura's option `deduplicate` stays off. It remembers paragraphs for the whole process and drops them from a page that is read again.
- trafilatura still drops some code blocks, mostly in tabs and folded examples. A hint that a page shows while the pointer is over a word stays in the code when it is part of the `pre` element. A page that holds hidden copies of its examples can show them twice.
- Two pages with the same opening and different bodies are both kept. A canonical URL that a page declares neither joins nor separates pages.

## Decision

- [trafilatura cleans pages before chunking](../../adr/0116-trafilatura-cleans-pages-before-chunking.md)
- [A page is simplified before its text is extracted](../../adr/0146-a-page-is-simplified-before-its-text-is-extracted.md)
- [The text of a page comes from its rendered HTML](../../adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)
- [Only pages with equal full text are duplicates](../../adr/0117-only-pages-with-equal-full-text-are-duplicates.md)
- [A search keeps the pages it split in time](../../adr/0140-a-search-keeps-the-pages-it-split-in-time.md)
