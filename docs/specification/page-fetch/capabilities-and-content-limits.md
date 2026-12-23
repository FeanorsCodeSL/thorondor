# Capabilities and content limits
[Page fetch](README.md) · [System specification](../README.md)

What each fetch capability changes, and how much of a page is kept. Read this page before you add a capability or change a size limit. The accepted values and the default list are in `FETCH_CAPABILITIES` and `DEFAULT_FETCH_CAPABILITIES` in `thorondor_contracts.py`, and the request fields are listed by the [Agent interface](../agent-interface/README.md).

## Capabilities

| Capability | Effect |
|---|---|
| `markdown` | Returns the cleaned Markdown |
| `links` | Returns the link groups that Crawl4AI reported |
| `metadata` | Returns the page metadata that Crawl4AI reported |
| `raw_html` | Returns the HTML of the page as Crawl4AI sent it |
| `pdf` | Accepts a page of type `application/pdf` |
| `document` | Accepts a Word (`.doc`, `.docx`), RTF or OpenDocument text page, by content type |
| `javascript` | Separates the [cache key](page-cache.md#cache-key) of the result; the page is rendered in the browser with or without it |

- A result repeats the requested capabilities, sorted. A field of a capability that was not requested stays empty.
- A capability that the extractor does not declare gives every URL the outcome `unsupported_capability`. `Crawl4aiExtractor` declares all seven, so in production this outcome comes from the content type of a page: a PDF without `pdf`, or a document without `document`.
- A page without a content type is accepted.
- The request to Crawl4AI for a page is the same for every capability list. Capabilities decide what is accepted and returned, not what is rendered.
- With `markdown` and without `raw_html`, a page may be read at its [machine-readable address](crawl4ai-client.md#machine-readable-addresses). Such a page has no HTML, so `links` and `metadata` stay empty. A request with a [structured format](structured-formats.md) always reads the normal page.

## Limits

| Kept from a page | Limit | Above the limit |
|---|---|---|
| What is returned of one page: the cleaned Markdown with `markdown`, and the raw HTML with `raw_html`, in UTF-8 bytes | `MAX_CONTENT_BYTES` | The outcome is `content_too_large`; no part of the page is returned |
| The Crawl4AI answer for one URL | `MAX_CRAWL_RESPONSE_BYTES` | Reading stops; the outcome is `content_too_large` |
| Metadata | 32 items, 4,096 bytes, 8 levels | The rest is left out |
| Links | 64 items, 8,192 bytes, 8 levels | The rest is left out |
| Title | 1,024 bytes | Cut |
| Each response header | 1,024 bytes | The header is left out |

- The limit of the links applies to what a result returns. A site map and a site crawl follow every link that Crawl4AI reports (`link_targets` of `FetchStageOutcome`), within [their own limits](../site-crawl/site-map.md#limits).
- `MAX_CONTENT_BYTES` applies to a known-URL fetch, a site crawl and a crawl job, in `materialize_fetch_result` of `orchestrator/fetch_pipeline.py`. HTML that is read and discarded does not count, nor does a structured payload. For a page from a machine-readable address, the Markdown that was built from the answer counts.
- `robots.txt` and sitemap files have [their own limits](../site-crawl/README.md). A search applies only `MAX_CRAWL_RESPONSE_BYTES`.
- Items are counted at every level, keys are read in alphabetical order, and an item that does not fit ends the object or list it is in. The code is `_bounded_json_mapping` in `orchestrator/clients/crawl4ai_client.py`.
- Of the page's response headers, only `content-type`, `etag`, `last-modified` and `retry-after` are kept.
- `_bound_fetch_results` in `orchestrator/fetch_pipeline.py` shortens the [structured payloads](structured-formats.md#limits) of a result that is too large for the response. Markdown and raw HTML are not shortened.

## Decision

- [An unsupported capability is an outcome](../../adr/0205-an-unsupported-capability-is-an-outcome.md)
- [Only four response headers are kept](../../adr/0209-only-four-response-headers-are-kept.md)
- [The size limit counts what is returned](../../adr/0237-the-size-limit-counts-what-is-returned.md)
- [Some sites are read at their machine-readable address](../../adr/0239-some-sites-are-read-at-their-machine-readable-address.md)
