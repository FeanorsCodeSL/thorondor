# Cleaning and deduplication
[Search](README.md) · [System specification](../README.md)

How a fetched page becomes the cleaned Markdown that a search cites, and when two pages count as one. Read this page before you change the extractor, its options or the duplicate rule.

[Page fetch](../page-fetch/README.md) owns how Crawl4AI fetches a page. It uses the same cleaner, `MarkdownCleanerImpl` in `orchestrator/markdown_cleaner.py`.

## Flow

1. `_clean_pages` in `orchestrator/pipeline.py` cleans each fetched page. When the page has HTML, `PageHtml` in `orchestrator/page_html.py` [simplifies](#simplified-html) the page [as the browser rendered it](../page-fetch/crawl4ai-client.md#flow), and `trafilatura.extract` turns the result into Markdown. A result that holds too little of the page leads to a [second attempt](#second-attempt).
2. When trafilatura fails or returns nothing, or the page has no HTML, the cleaned Markdown is Crawl4AI's Markdown without leading and trailing whitespace.
3. The page keeps Crawl4AI's Markdown as `original_markdown`. A request with `include_raw_markdown` [returns both](response-assembly.md#raw-markdown).
4. `extract_document_metadata` reads the [citation metadata](citation-metadata.md) from the HTML.
5. `content_dedup` in `orchestrator/content_dedup.py` keeps the first of the pages whose whole cleaned Markdown is equal after every run of whitespace becomes one space. The pages are in the order of [URL selection](url-selection.md).
6. Each remaining page gets a `source_id`, counted from 1.
7. `ChunkerClient` in `orchestrator/clients/chunker_client.py` sends each page to `POST /chunk` with `source_type` `ORCHESTRATOR_MARKDOWN`, at most `CHUNK_CONCURRENCY` at a time for the whole process. It cuts a text of more than 200,000 characters, the limit of the service, at the last paragraph break in the second half of that limit, without one at the last white space, and without that at the limit. So a short introduction before one very long block, such as a table, is not all that is kept. [Chunking](../chunking/README.md) owns the split, and [Degraded modes](degraded-modes.md#chunking-service) says what a page without chunks does.

The cleaned Markdown is final here: the comparison of duplicates, evidence offsets, `document_id` and `evidence_id` refer to all of it, also when the text that is sent was cut ([Evidence identity](evidence-identity.md)).

## Simplified HTML

- `noscript` elements are removed. They hold what a browser without scripts would show, such as "JavaScript is disabled", and the page was rendered with scripts.
- Each `pre` element becomes one plain code block with the text that a reader sees. Buttons, menus and elements with `aria-hidden="true"`, such as line numbers, are left out. Rows made of `div`, `p`, `li` or `tr` elements and `br` become lines. The language comes from `data-language` or from a class that starts with `language-` or `lang-`.
- trafilatura drops `figure`, `fieldset` and `label` elements and those whose class or ID looks like a menu or a toolbar. A `figure`, `fieldset` or `label` around a code block therefore becomes a `div`, and the `div` directly around a single code block loses its class and ID.
- A code block outside a table is written as a fenced block, also when it has one line.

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
- A code block inside a table is written on one line.
- Two pages with the same opening and different bodies are both kept. A canonical URL that a page declares neither joins nor separates pages.

## Decision

- [trafilatura cleans pages before chunking](../../adr/0116-trafilatura-cleans-pages-before-chunking.md)
- [A page is simplified before its text is extracted](../../adr/0146-a-page-is-simplified-before-its-text-is-extracted.md)
- [The text of a page comes from its rendered HTML](../../adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)
- [Only pages with equal full text are duplicates](../../adr/0117-only-pages-with-equal-full-text-are-duplicates.md)
- [A search keeps the pages it split in time](../../adr/0140-a-search-keeps-the-pages-it-split-in-time.md)
