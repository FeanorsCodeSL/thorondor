# Request fields
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields, limits and defaults of every request. The REST routes validate them with the Pydantic models in `orchestrator/models.py` and `thorondor_contracts.py`, and the MCP tools build the same models from their arguments ([MCP tools](mcp-tools.md)). Every request model sets `extra="forbid"`, so an unknown or retired field fails with `422` over REST and an argument error over MCP before any work starts ([Errors and status codes](errors-and-status-codes.md)).

## `SearchRequest`

| Field | Type | Default | Meaning |
|---|---|---|---|
| `query` | string, 1 to 500 characters | Required | The question or the search terms |
| `search_profile` | `quick`, `research` or `deep`, or `null` | `null` | Takes the operator's `token_budget`, `max_urls` and `max_passages` of that profile; an explicit field of the request replaces the profile's value |
| `token_budget` | integer, 1 to 16000, or `null` | `null` | Most tokens that the passages hold together. `null` takes the profile's value, or the operator's default without a profile |
| `max_urls` | integer, 1 to 20, or `null` | `null` | Most pages to read. `null` takes the profile's value, or the operator's default without a profile. `MAX_INTERNAL_FANOUT` caps the result |
| `max_passages` | integer, 1 to 50, or `null` | `null` | Most passages to return. `null` takes the profile's value; without a profile no count applies |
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

`CrawlRequest` has every field of [`MapRequest`](#maprequest) and one more. Duplicate `capabilities` are refused with `422`.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `capabilities` | list of 1 to 7 values: `markdown`, `javascript`, `links`, `metadata`, `raw_html`, `pdf` or `document` | `markdown`, `javascript`, `links`, `metadata` | What each page result must hold, without duplicates |

## Decision

- [Request bounds live on the shared models](../../adr/0606-request-bounds-live-on-the-shared-models.md)
