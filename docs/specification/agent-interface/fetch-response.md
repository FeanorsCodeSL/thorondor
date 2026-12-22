# Fetch response
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields that `POST /v1/fetch` and the tool `web_fetch` return. A crawl and a crawl-job result page return the same [`FetchResult`](#fetchresult) per page. [Page fetch](../page-fetch/README.md) owns how the values are produced.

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
| `elapsed_ms` | integer, 0 or more | Duration of the page request; `0` for a cached result |
| `capabilities` | list of values: `markdown`, `javascript`, `links`, `metadata`, `raw_html`, `pdf` or `document` | Capabilities of the request, sorted |
| `markdown` | string, or `null` | Cleaned Markdown, with the capability `markdown` |
| `raw_html` | string, or `null` | HTML of the page, with the capability `raw_html` |
| `links` | object | Links that Crawl4AI reports, bounded, with the capability `links` |
| `metadata` | object | Page metadata that Crawl4AI reports, bounded, with the capability `metadata` |
| `structured` | list of up to 4 [`StructuredExtraction`](structured-results.md#structuredextraction) | One entry per requested structured format ([Structured results](structured-results.md)) |
| `response_headers` | object of strings | Only `content-type`, `etag`, `last-modified` and `retry-after` |
| `cache` | [`FetchCacheInfo`](#fetchcacheinfo) | Relation of the result to the page cache |
| `change` | [`PageChange`](#pagechange), or `null` | Comparison with the stored copy; `null` when the cache is not in use |
| `diff` | [`PageDiff`](#pagediff), or `null` | Lines that differ from the stored copy; `null` when there is no difference to show |
| `watch` | [`TargetWatchResult`](#targetwatchresult), or `null` | Result of the request's `watch` |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

### `FetchCacheInfo`

| Field | Type | Meaning |
|---|---|---|
| `state` | `fresh`, `stale`, `revalidated` or `bypass` | How the cache served the result |
| `reason` | string, up to 64 characters | Why ([Page fetch](../page-fetch/README.md) owns the values) |
| `age_s` | number, 0 or more, or `null` | Age of the cached copy in seconds |

### `PageChange`

| Field | Type | Meaning |
|---|---|---|
| `state` | `new`, `same`, `changed` or `removed` | Result of the comparison; `removed` stands for page status 404 or 410 |
| `previous_sha256` | 64 hexadecimal characters, or `null` | Hash of the stored Markdown |
| `current_sha256` | 64 hexadecimal characters, or `null` | Hash of the current Markdown |
| `previous_status` | integer, 100 to 599, or `null` | Stored HTTP status |
| `current_status` | integer, 100 to 599, or `null` | Current HTTP status |

### `PageDiff`

| Field | Type | Meaning |
|---|---|---|
| `truncated` | boolean | `true` when the pages exceed the diff limits or lines were left out |
| `previous_lines` | integer, 0 or more | Lines of the stored Markdown |
| `current_lines` | integer, 0 or more | Lines of the current Markdown |
| `added_lines` | list of up to 24 strings | Lines only in the current Markdown |
| `removed_lines` | list of up to 24 strings | Lines only in the stored Markdown |
| `changed_sections` | list of up to 24 strings | Headings of the sections that differ |

### `TargetWatchResult`

| Field | Type | Meaning |
|---|---|---|
| `resolution` | `found`, `missing`, `ambiguous` or `unsupported` | Whether the element was found |
| `state` | `new`, `same`, `changed` or `removed`, or `null` | Comparison with the stored state |
| `previous` | [`TargetWatchSnapshot`](#targetwatchsnapshot), or `null` | Stored state |
| `current` | [`TargetWatchSnapshot`](#targetwatchsnapshot), or `null` | Current state |
| `condition_met` | boolean | `true` only when the element changed from the expected state to the desired one |

### `TargetWatchSnapshot`

| Field | Type | Meaning |
|---|---|---|
| `text` | string, up to 1024 characters | Text of the element |
| `attributes` | object of strings, up to 32 entries | The attributes that the watch names |

## `FetchStats`

| Field | Type | Meaning |
|---|---|---|
| `requested` | integer, 0 or more | URLs in the request |
| `succeeded` | integer, 0 or more | Results with the outcome `content` |
| `failed` | integer, 0 or more | All other results |
| `outcomes` | list of [`FetchOutcomeCount`](search-response.md#fetchoutcomecount) | Results per outcome code |
| `elapsed_ms` | integer, 0 or more | Duration of the request |
| `cache_fresh` | integer, 0 or more | Results with cache state `fresh` |
| `cache_stale` | integer, 0 or more | Results with cache state `stale` |
| `cache_revalidated` | integer, 0 or more | Results with cache state `revalidated` |
| `cache_bypassed` | integer, 0 or more | Results with cache state `bypass` |

## Limits

- `links` holds up to 64 items and 8192 bytes, and `metadata` up to 32 items and 4096 bytes (`orchestrator/clients/crawl4ai_client.py`).
- `response_headers` never holds another header of the page.
- With `retrieval_method` `site_api`, `status_code` and `content_type` are `null`, and `links`, `metadata` and `response_headers` are empty.
- When a fetch response would exceed the response limit, the largest structured results lose items first ([Request limits](request-limits.md)).
