# Crawl scope
[Site crawl](README.md) · [System specification](../README.md)

Which URLs a map or crawl may fetch. `CrawlPolicy` and `CrawlFrontier` in `orchestrator/crawl_policy.py` decide it for the seed, sitemap entries, search results, page links and the final URL of every page.

## Flow

1. `CrawlPolicy.normalize` resolves the URL against the effective URL of the seed, removes the fragment and dot segments, and lowers the scheme. With `query_parameters` `strip` it also removes the query. A URL that carries a user name or password or has an invalid host is not valid.
2. `CrawlPolicy.rejection_reason` applies the rules of the table below, in that order.
3. The address and the operator's domain lists are checked ([URL safety](../url-safety/README.md)).
4. The [robots policy](robots-policy.md) of the URL's origin is applied.
5. An admitted URL enters the queue once. Two URLs are the same when their deduplication keys from `orchestrator/url_identity.py` are equal ([URL safety](../url-safety/README.md)).

| Reason | Rule |
|---|---|
| `invalid_url` | The URL could not be normalized |
| `depth_exceeded` | The URL is deeper than `max_depth`, counted in links from the seed, a sitemap entry or a search result |
| `outside_origin` | Scheme, host and port differ from the effective URL. `include_subdomains` also accepts hosts below its host, with the same scheme and port |
| `outside_seed_path` | The path is outside the directory of the effective URL, unless `include_parent_paths` is set |
| `query_excluded` | The URL has a query and `query_parameters` is `exclude` |
| `excluded_path` | The path matches a pattern of `exclude_paths` |
| `outside_included_paths` | `include_paths` is set and no pattern matches the path |
| `unsupported_file_type` | The extension of the path is not in `allowed_file_extensions` |
| `unsafe_target` | Step 3 refused the URL |
| `robots_refused` | Step 4 refused the URL |

The directory of the effective URL is its path up to the last `/`: `/docs/` for both `/docs/start` and `/docs/`, and the whole origin for `/docs`.

## Redirects

The final URL of a fetched page passes the same rules again. A final URL that fails marks the record `failed` with the reason of the table, except that an unsafe address has the reason `unsafe_redirect`. Its content is dropped and its links are not followed. The seed is different: its final URL defines the scope.

## Limits

- The seed gets no exception. A seed whose extension is not allowed, or that `include_paths` does not match, ends the operation as `no_admitted_urls`.
- Patterns are shell-style globs matched against the path only, with case. `*` also matches `/`.
- An extension is the text from the last dot of the last path segment, so `/docs/v1.2` has the extension `.2`.
- URLs outside the origin and its subdomains cannot be admitted.
- A URL above 8,192 bytes gets no record and counts as left out by `max_discovered_urls`.

## Decision

- [The default scope is the origin and directory of the seed's final URL](../../adr/0313-default-scope-is-the-seed-directory.md)
- [Path filters are globs, not regular expressions](../../adr/0314-path-filters-are-globs.md)
