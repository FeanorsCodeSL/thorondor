# Request fields
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields, limits and defaults of every request. The REST routes validate them with the Pydantic models in `orchestrator/models.py` and `thorondor_contracts.py`, and the MCP tools build the same models from their arguments ([MCP tools](mcp-tools.md)). A value outside a limit fails before any work starts ([Errors and status codes](errors-and-status-codes.md)).

## `SearchRequest`

| Field | Type | Default | Meaning |
|---|---|---|---|
| `query` | string, 1 to 500 characters | Required | The question or the search terms |
| `search_profile` | `quick`, `research` or `deep`, or `null` | `null` | Takes the operator's `token_budget`, `max_urls` and `max_passages` of that profile; an explicit field of the request replaces the profile's value |
| `token_budget` | integer, 1 to 16000, or `null` | `null` | Most tokens that the passages hold together. `null` takes the profile's value, or the operator's default without a profile |
| `max_urls` | integer, 1 to 20, or `null` | `null` | Most pages to read. `null` takes the profile's value, or the operator's default without a profile. `MAX_INTERNAL_FANOUT` caps the result |
| `max_passages` | integer, 1 to 50, or `null` | `null` | Most passages to return. `null` takes the profile's value; without a profile no count applies |
| `decompose` | boolean | `true` | `true` lets the planner split the query into sub-queries; `false` searches the query as it is |
| `freshness` | `day`, `week`, `month` or `year`, or `null` | `null` | Passes the time range to the search engines |
| `domains` | list of strings, or `null` | `null` | Keeps only results on these hosts and their subdomains. It narrows an operator allowlist and never widens it. An empty list applies no filter |
| `exclude_domains` | list of strings, or `null` | `null` | Drops results on these hosts and their subdomains, in addition to the operator's blocklist |
| `include_raw_markdown` | boolean | `false` | `true` adds `raw_markdown` to the response |
| `topic` | `general`, `code` or `science` | `general` | `code` and `science` ask the [sources of that topic](../search/discovery-and-engines.md#sources) beside the general ones. `null` is refused; leave the field out instead |

The operator's defaults and the values of each profile are environment variables ([Deployment](../deployment/README.md)).

## `FetchRequest`

| Field | Type | Default | Meaning |
|---|---|---|---|
| `urls` | list of 1 to 4 strings, each 1 to 8192 characters | Required | The pages to read, without duplicates |
| `capabilities` | list of 1 to 7 values: `markdown`, `javascript`, `links`, `metadata`, `raw_html`, `pdf` or `document` | `markdown`, `javascript`, `links`, `metadata` | What each result must hold, without duplicates |
| `structured_formats` | list of up to 4 values: `links`, `tables`, `json_ld` or `json_schema` | Empty list | Structured results to extract, without duplicates |
| `extraction_schema` | object, or `null` | `null` | Schema for `json_schema` ([Extraction schema](#extraction-schema)) |
| `force_refresh` | boolean | `false` | `true` skips a fresh cached copy and fetches the page |
| `stale_while_revalidate` | boolean | `false` | `true` accepts a stale cached copy and starts a refresh in the background. A request with `watch` or `force_refresh` ignores it |
| `watch` | [`TargetWatch`](#targetwatch), or `null` | `null` | One element of the page to observe |

A structured format needs a capability in the same request:

| Structured format | Capability it needs |
|---|---|
| `links` | `links` |
| `tables` | `markdown` |
| `json_ld` | `metadata` |
| `json_schema` | `markdown` |

`json_schema` and `extraction_schema` are valid only together. A crawl with a schema has `max_pages` of up to 4.

### `TargetWatch`

| Field | Type | Default | Meaning |
|---|---|---|---|
| `target` | [`TargetLocator`](#targetlocator) | Required | The element to find |
| `desired` | [`TargetState`](#targetstate) | Required | The state that satisfies the watch |
| `expected` | [`TargetState`](#targetstate), or `null` | `null` | The state the element must have had before the change. `null` accepts any state other than `desired` |
| `match` | `exact` or `contains` | `exact` | How a state is compared with the element |

### `TargetLocator`

Exactly one of `css`, `role` and `text` is set.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `css` | string, 1 to 256 characters, or `null` | `null` | One compound CSS selector, without `,`, `:`, `>`, `+`, `~`, `*` or a space |
| `role` | `button`, `link`, `heading`, `checkbox`, `radio`, `textbox`, `combobox` or `img`, or `null` | `null` | The role of the element |
| `name` | string, 1 to 1024 characters, or `null` | `null` | The accessible name of the element; valid only with `role` |
| `text` | string, 1 to 1024 characters, or `null` | `null` | Text that the element contains; valid only with `section` |
| `section` | string, 1 to 1024 characters, or `null` | `null` | The heading of the section that holds the element |

### `TargetState`

A state is either `text`, or `attribute` with `value`.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text` | string, 1 to 1024 characters, or `null` | `null` | The text of the element; valid only without `attribute` and `value` |
| `attribute` | string, 1 to 64 characters, matching `^[A-Za-z_:][A-Za-z0-9_.:-]*$`, or `null` | `null` | The name of an attribute; needs `value` |
| `value` | string, up to 1024 characters, or `null` | `null` | The value of that attribute; needs `attribute`, and must not be blank with `match` set to `contains` |

### Extraction schema

`validate_extraction_schema` in `orchestrator/schema_contract.py` accepts a JSON object with these limits:

- The root has `type` set to `object`.
- Only the keywords `type`, `properties`, `required`, `items`, `description` and `enum` are valid.
- `type` is one of `object`, `array`, `string`, `number`, `integer` and `boolean`. An `object` needs `properties` and an `array` needs `items`.
- The schema has up to 16384 UTF-8 bytes, 5 levels and 32 properties in total.
- A property name has 1 to 128 characters, a `description` up to 1024 UTF-8 bytes, and an `enum` 1 to 32 scalar values of the declared type.

## `MapRequest`

| Field | Type | Default | Meaning |
|---|---|---|---|
| `url` | string, 1 to 8192 characters | Required | The seed page. The limit counts characters and UTF-8 bytes |
| `sitemap` | `include`, `only` or `skip` | `include` | `include` reads sitemaps and follows links, `only` follows no links, `skip` reads no sitemap |
| `max_depth` | integer, 0 to 5 | `2` | Most link steps from the seed |
| `max_pages` | integer, 1 to 20 | `10` | Most pages to request, the seed included |
| `max_discovered_urls` | integer, 1 to 500 | `200` | Most URL records to keep |
| `include_parent_paths` | boolean | `false` | `true` admits paths outside the folder of the seed |
| `include_subdomains` | boolean | `false` | `true` admits subdomains of the seed's host |
| `include_paths` | list of up to 32 strings, each 1 to 256 characters | Empty list | Path patterns to admit, without duplicates. A pattern starts with `/` |
| `exclude_paths` | list of up to 32 strings, each 1 to 256 characters | Empty list | Path patterns to refuse, without duplicates. A pattern starts with `/` |
| `query_parameters` | `preserve`, `strip` or `exclude` | `preserve` | `preserve` keeps the query string, `strip` removes it, `exclude` refuses a URL that has one |
| `allowed_file_extensions` | list of 1 to 16 strings | empty, `.htm`, `.html`, `.pdf` | Extensions to admit, without duplicates in any letter case. Each is empty (no extension) or starts with `.` and has up to 16 characters |
| `include_search` | boolean | `false` | `true` adds the results of a `site:` search to the discovered URLs |

## `CrawlRequest`

`CrawlRequest` has every field of [`MapRequest`](#maprequest) and three more. The capability rule of [`FetchRequest`](#fetchrequest) holds.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `capabilities` | list of 1 to 7 values: `markdown`, `javascript`, `links`, `metadata`, `raw_html`, `pdf` or `document` | `markdown`, `javascript`, `links`, `metadata` | What each page result must hold, without duplicates |
| `structured_formats` | list of up to 4 values: `links`, `tables`, `json_ld` or `json_schema` | Empty list | Structured results to extract from each page, without duplicates |
| `extraction_schema` | object, or `null` | `null` | Schema for `json_schema` ([Extraction schema](#extraction-schema)) |

## Crawl-job headers

| Header | Routes | Limits | Meaning |
|---|---|---|---|
| `X-Thorondor-Job-Scope` | Every crawl-job route; required | 1 to 128 UTF-8 bytes after trimming, no character below U+0020 | A name the caller chooses. A job is visible only with the scope that created it. The scope groups jobs and does not authenticate anyone |
| `Idempotency-Key` | `POST /v1/crawl/jobs`; required | 1 to 128 UTF-8 bytes after trimming, no character below U+0020 | A repeated key with the same request in the same scope returns the existing job |

The path parameter `job_id` is 32 lowercase hexadecimal characters; any other value is `404`. [Site crawl](../site-crawl/README.md) owns how a job runs, expires and is replayed.

## Crawl-job result parameters

`GET /v1/crawl/jobs/{job_id}/results` takes these query parameters:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `cursor` | string, up to 512 characters | The first result | The `next_cursor` of the page before |
| `max_items` | integer, 1 to 20 | `CRAWL_JOB_RESULT_PAGE_MAX_ITEMS` | Most results in the page. A value above the default is `400` |
| `max_bytes` | integer, 1 or more | `CRAWL_JOB_RESULT_PAGE_MAX_BYTES` | Most bytes of results in the page. A value above the default is `400` |

## Decision

- [Request bounds live on the shared models](../../adr/0606-request-bounds-live-on-the-shared-models.md)
