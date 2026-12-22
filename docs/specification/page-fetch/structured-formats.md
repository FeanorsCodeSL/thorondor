# Structured formats
[Page fetch](README.md) · [System specification](../README.md)

How a request asks for structured output, and what the formats `links`, `tables` and `json_ld` return. Read this page before you change `orchestrator/structured_extraction.py` or the rules that validate `structured_formats`. The format `json_schema` has its own page, [Schema extraction](schema-extraction.md). Known-URL fetch and [Site crawl](../site-crawl/README.md) share these formats; the payload fields are listed by the [Agent interface](../agent-interface/README.md).

Structured output is returned only when the request names a format in `structured_formats`. Each named format gets its own entry, in request order, with its own `status`.

## Request rules

| Format | Capability the request must include |
|---|---|
| `links` | `links` |
| `tables` | `markdown` |
| `json_ld` | `metadata` |
| `json_schema` | `markdown`, and an `extraction_schema` |

The request model refuses an unknown format, a repeated format, a format without its capability, and `json_schema` without `extraction_schema` or the reverse.

A request with any structured format never uses the page cache. Its results have `cache.state` `bypass` and `cache.reason` `structured_source_required`, no `change` and no `diff`. The request may still carry `force_refresh`, `stale_while_revalidate` or `watch`: the first two have no effect, and the watch returns `resolution` `unsupported`.

## Flow

1. The parser reads the raw HTML of a `content` page, or its HTML when there is no raw HTML.
2. `links` and `tables` skip `script`, `style`, `noscript` and `template` elements, and elements hidden by `hidden`, `aria-hidden="true"`, `display:none` or `visibility:hidden` in the `style` attribute.
3. `links` returns each `http` or `https` link with its absolute URL, text, title and `rel`, and `internal` when it has the origin of the page, else `external`.
4. `tables` returns each table that has at least one cell, with its caption, its rows, and the header flag and spans of each cell.
5. `json_ld` reads `<script type="application/ld+json">` elements and returns a document for each `Product` and each `Article`, `NewsArticle` or `BlogPosting`, at the top level or inside `@graph`. A node that is both an article and a product is skipped, and so is every other type.
6. Every value carries a source reference: the document ID, the SHA-256 of the cleaned Markdown and of the whole HTML, the final URL, and the character range of its element in the HTML. A JSON-LD field points to the `<script>` element that declares it.

## Status

| Status | Meaning |
|---|---|
| `ok` | At least one item, and nothing was cut |
| `empty` | The page has no such item |
| `truncated` | A limit cut the source, an item or a text, a JSON-LD block was unreadable, or the parser failed; the items found before are kept |
| `unsupported` | The page is not `content`, or it has no HTML. There is no document ID and no payload |

## Limits

| Limit | Value |
|---|---|
| HTML read | The first 1,048,576 bytes; the rest is counted in `omitted_source_bytes` |
| Links | 100 |
| Tables | 20, with 100 rows each and 1,000 cells in total |
| JSON-LD | 16 documents and 16 script blocks of 65,536 bytes each |
| One text | 4,096 characters |

- `omitted_items` counts what was left out: links, table cells, or JSON-LD blocks and documents. From one JSON-LD block, only the first 16 top-level nodes and the first 16 nodes of `@graph` are read, and the nodes after them are not counted.
- In a known-URL fetch, each result has an equal share of `MAX_RESPONSE_BODY_BYTES` minus 65,536 bytes. When a result is larger than its share, its largest structured payload loses its last item, again and again, until the result fits or no item is left. The status of that payload becomes `truncated`; a `json_schema` payload is [dropped as a whole](schema-extraction.md#failures).
- Extracted values are page data: each one is marked `trust` `untrusted`.

## Decision

- [Structured values point to their source](../../adr/0210-structured-values-point-to-their-source.md)
- [Conflicting structured formats are refused](../../adr/0211-conflicting-structured-formats-are-refused.md)
- [JSON-LD returns only articles and products](../../adr/0212-json-ld-returns-only-articles-and-products.md)
- [Structured requests bypass the page cache](../../adr/0213-structured-requests-bypass-the-page-cache.md)
- [Structured payloads are shortened to fit the response](../../adr/0219-structured-payloads-are-shortened-to-fit-the-response.md)
