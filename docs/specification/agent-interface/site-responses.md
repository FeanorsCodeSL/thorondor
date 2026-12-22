# Map and crawl responses
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields that `POST /v1/map`, `POST /v1/crawl` and the tools `web_map` and `web_crawl` return. [Site crawl](../site-crawl/README.md) owns how the values are produced.

## `MapResponse`

| Field | Type | Meaning |
|---|---|---|
| `requested_url` | string | Seed of the request |
| `effective_url` | string, or `null` | Seed after redirects |
| `requested_origin` | string, or `null` | Origin of the requested seed |
| `effective_origin` | string, or `null` | Origin of the seed after redirects |
| `outcome` | [site outcome](outcome-codes.md#site-outcomes) | How the operation ended |
| `urls` | list of [`SiteUrlRecord`](#siteurlrecord) | The URLs considered |
| `stats` | [`SiteStats`](#sitestats) | Counters of the operation |
| `warnings` | list of up to 32 strings | Conditions that reduced the result |
| `schema_version` | always `thorondor.map.v1` | Schema version of this object |

## `CrawlResponse`

| Field | Type | Meaning |
|---|---|---|
| `requested_url` | string | Seed of the request |
| `effective_url` | string, or `null` | Seed after redirects |
| `requested_origin` | string, or `null` | Origin of the requested seed |
| `effective_origin` | string, or `null` | Origin of the seed after redirects |
| `outcome` | [site outcome](outcome-codes.md#site-outcomes) | How the operation ended |
| `urls` | list of [`SiteUrlRecord`](#siteurlrecord) | The URLs considered |
| `results` | list of [`FetchResult`](fetch-response.md#fetchresult) | One result per page with content |
| `stats` | [`SiteStats`](#sitestats) | Counters of the operation |
| `warnings` | list of up to 32 strings | Conditions that reduced the result |
| `schema_version` | always `thorondor.crawl.v1` | Schema version of this object |

An operation that stops early is a success with another `outcome` than `completed`; the response is still `200`.

## `SiteUrlRecord`

| Field | Type | Meaning |
|---|---|---|
| `url` | string | The URL |
| `depth` | integer, 0 or more | Link steps from the seed |
| `sources` | list of 1 to 4 values: `seed`, `sitemap`, `link` or `search` | How the URL was found |
| `states` | list of 1 to 7 values: `discovered`, `admitted`, `queued`, `fetched`, `filtered`, `failed` or `cancelled` | The states it passed, in order |
| `reason` | string, up to 64 characters, or `null` | Why it was filtered, failed or cancelled ([Site crawl](../site-crawl/README.md) owns the values) |
| `modified_at` | string, up to 128 characters, or `null` | Modification date from the sitemap |
| `priority` | number, 0 to 1, or `null` | Priority from the sitemap |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `SiteStats`

| Field | Type | Meaning |
|---|---|---|
| `discovered` | integer, 0 or more | Records that reached `discovered` |
| `admitted` | integer, 0 or more | Records that reached `admitted` |
| `queued` | integer, 0 or more | Records that reached `queued` |
| `fetched` | integer, 0 or more | Records that reached `fetched` |
| `filtered` | integer, 0 or more | Records that reached `filtered` |
| `failed` | integer, 0 or more | Records that reached `failed` |
| `cancelled` | integer, 0 or more | Records that reached `cancelled` |
| `omitted` | integer, 0 or more | URLs without a record in `urls`: the sum of the next two counters |
| `discovery_limit_omitted` | integer, 0 or more | URLs left out by `max_discovered_urls` |
| `response_budget_omitted` | integer, 0 or more | Records left out by the response limit |
| `results_omitted` | integer, 0 or more | Page results left out by the response limit |
| `pages_succeeded` | integer, 0 or more | Page requests with the outcome `content` |
| `pages_failed` | integer, 0 or more | All other page requests |
| `sitemap_documents_attempted` | integer, 0 or more | Sitemap requests |
| `sitemap_documents` | integer, 0 or more | Sitemaps read |
| `sitemap_entries` | integer, 0 or more | Entries in those sitemaps |
| `sitemap_truncated` | integer, 0 or more | Sitemaps cut at the entry limit |
| `robots_documents_attempted` | integer, 0 or more | Requests for `robots.txt` |
| `non_http_urls_skipped` | integer, 0 or more | URLs with another scheme than `http` or `https` |
| `robots_state` | `available`, `unavailable` or `unreachable`, or `null` | Robots rules of the effective origin |
| `robots_source` | `network` or `cache`, or `null` | Where those rules came from |
| `source_counts` | list of up to 4 [`SiteSourceCount`](#sitesourcecount) | Records per source |
| `fetch_outcomes` | list of up to 17 [`FetchOutcomeCount`](search-response.md#fetchoutcomecount) | Page requests per outcome code |
| `elapsed_ms` | integer, 0 or more | Duration of the operation |

### `SiteSourceCount`

| Field | Type | Meaning |
|---|---|---|
| `source` | `seed`, `sitemap`, `link` or `search` | Source |
| `count` | integer, 1 or more | Records that name it |

## Limits

- `urls` uses up to a quarter of `MAX_RESPONSE_BODY_BYTES`, and `results` up to a half. What does not fit is counted in `stats` and named in `warnings`.
