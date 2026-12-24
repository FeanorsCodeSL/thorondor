# Fetch response
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields that `POST /v1/fetch` and the tool `web_fetch` return. A crawl returns the same [`FetchResult`](#fetchresult) per page. [Page fetch](../page-fetch/README.md) owns how the values are produced.

## `FetchResponse`

| Field | Type | Meaning |
|---|---|---|
| `results` | list of [`FetchResult`](#fetchresult) | One result per URL, in the order of the request |
| `stats` | [`FetchStats`](#fetchstats) | Counters of the request |
| `schema_version` | always `thorondor.fetch.v1` | Schema version of this object |

A page that fails is a result with another outcome than `content`; the response is still `200`.

## `FetchResult`

| Field | Type | Meaning |
|---|---|---|
| `requested_url` | string | URL of the request |
| `final_url` | string, or `null` | URL after redirects; with `retrieval_method` `site_api`, the requested URL |
| `outcome` | [fetch outcome code](outcome-codes.md#fetch-outcome-codes) | What happened to the page; only `content` carries text |
| `retryable` | boolean | Whether a later attempt can succeed |
| `status_code` | integer, 100 to 599, or `null` | HTTP status of the page |
| `content_type` | string, or `null` | Media type of the page |
| `title` | string, or `null` | Title of the page |
| `retrieval_method` | string, or `null` | How the page was read: `crawl4ai_browser`, or `site_api` for the [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses) of a page; `null` when no request was made |
| `elapsed_ms` | integer, 0 or more | Duration of the page request |
| `capabilities` | list of values: `markdown`, `javascript`, `links`, `metadata`, `raw_html`, `pdf` or `document` | Capabilities of the request, sorted |
| `markdown` | string, or `null` | Cleaned Markdown, with the capability `markdown` |
| `raw_html` | string, or `null` | HTML of the page, with the capability `raw_html` |
| `links` | object | Links that Crawl4AI reports, bounded, with the capability `links` |
| `metadata` | object | Page metadata that Crawl4AI reports, bounded, with the capability `metadata` |
| `response_headers` | object of strings | Only `content-type`, `etag`, `last-modified` and `retry-after` |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `FetchStats`

| Field | Type | Meaning |
|---|---|---|
| `requested` | integer, 0 or more | URLs in the request |
| `succeeded` | integer, 0 or more | Results with the outcome `content` |
| `failed` | integer, 0 or more | All other results |
| `outcomes` | list of [`FetchOutcomeCount`](search-response.md#fetchoutcomecount) | Results per outcome code |
| `elapsed_ms` | integer, 0 or more | Duration of the request |

## Limits

- `links` holds up to 64 items and 8192 bytes, and `metadata` up to 32 items and 4096 bytes (`orchestrator/clients/crawl4ai_client.py`).
- `response_headers` never holds another header of the page.
- With `retrieval_method` `site_api`, `status_code` and `content_type` are `null`, and `links`, `metadata` and `response_headers` are empty.
