# Page cache
[Page fetch](README.md) · [System specification](../README.md)

When a fetched page is stored, when a stored page is returned, and when it is deleted. Read this page before you change `orchestrator/page_cache.py`, the cache path of `orchestrator/fetch_pipeline.py`, or a `PAGE_CACHE_*` variable. What a stored page is compared with is in [Change detection](change-detection.md).

The cache is off unless `PAGE_CACHE_ENABLED` is `true`. Only a known-URL fetch reads or writes it: search, site map and site crawl always fetch live. With the cache off, no database file is created. The defaults and the validation of the variables are in [Deployment](../deployment/README.md).

## Flow

1. A request or URL that the cache does not serve is fetched live, with `cache.state` `bypass`:

   | `cache.reason` | Case |
   |---|---|
   | `disabled` | The cache is off, or the URL was refused before the fetch |
   | `structured_source_required` | The request names a [structured format](structured-formats.md) |
   | `raw_html_persistence_disabled` | The request asks for `raw_html` and `PAGE_CACHE_RAW_HTML_ENABLED` is `false` |
   | `unsupported_persistent_capability` | The request asks for `pdf` or `document` |
   | `url_credentials` | The URL holds a user name or a password |

2. The stored page is looked up by its [key](#cache-key). When its final URL differs from the requested one, that final URL must pass the URL check again and hold no credentials. Otherwise the stored page is deleted and the page is fetched live, with the reason `cached_final_url_policy`.
3. A stored page younger than `PAGE_CACHE_TTL_S` is returned: state `fresh`, reason `ttl`. `force_refresh` skips this step, and so does a [watch](target-watches.md) without stored history.
4. An older page is returned with state `stale` and reason `refresh_started` when the request sets `stale_while_revalidate`, does not set `force_refresh`, has no watch, and less than `PAGE_CACHE_STALE_S` has passed since the page stopped being fresh. A background task then refreshes it.
5. In every other case the whole page is fetched and compared, with state `revalidated`. The reason is `miss` for a page that was not stored and `full_refetch` for one that was. When another request refreshed the same key while this one waited, that result is used and the reason is `coalesced`.

The [URL check](../url-safety/README.md) runs before every lookup, so a stored page is not returned once the check refuses its URL. The cache reads no robots rules, because they do not apply to a [requested page](crawl4ai-client.md#identities).

## Cache key

`build_cache_key` hashes four things: the URL, the sorted capability list, `browser` or `http` for a request with or without `javascript`, and the name and version of the Markdown cleaner. `CACHE_IDENTITY_VERSION` in `orchestrator/page_cache.py` is hashed with them. It changes when the same page gives another text with the same cleaner, so that older stored pages are not used any more.

The URL has a lower-case scheme and host, no fragment and no default port. The path, the query, its order and `www` are kept, so `www.example.com` and `example.com` are two pages. Two requests with different capabilities have separate stored pages and separate history. The chunker and the embedding model are not part of the key.

## What is stored

- Only a `content` result, or a removal record: an `upstream_failure` with status `404` or `410`. Any other outcome is returned to the caller and leaves the stored page as it is; the caller gets the failure, not the older page.
- The requested and final URL with their query strings, outcome, status, title, cleaned Markdown and its SHA-256, links, metadata, the [four kept headers](capabilities-and-content-limits.md#limits), capabilities, cleaner version and times. Raw HTML is stored only when `PAGE_CACHE_RAW_HTML_ENABLED` is `true` and the request asks for `raw_html`.
- The states of the target watches of that page.

## Retention

A stored page is deleted `PAGE_CACHE_RETENTION_S` after its fetch. Reading it does not extend that time; storing a new fetch starts it again. The page's watch history is deleted with it. `SqlitePageCache` deletes expired pages when it opens the database, when it reads one, and in a background task that wakes at the next deadline. Turning the cache off stops reads and writes and leaves the database file in place. The [maintenance command](cache-maintenance.md) deletes one URL or all expired pages.

## Limits

- The database is one SQLite file at `PAGE_CACHE_PATH`. A file that SQLite cannot read is renamed to `<name>.corrupt-<UTC time>` at startup and a new database is created; retention does not cover the renamed file. A database of a newer schema version stops the startup. A row that cannot be decoded is deleted and counts as a miss.
- The database holds page text and complete URLs. An operator who turns the cache on decides how long these copies may live, and keeps the volume that holds the file out of backups that must not keep them.
- The key does not say how a page was read. A question or a README from its [machine-readable address](crawl4ai-client.md#machine-readable-addresses) and its normal page share one stored page, and so do two addresses that differ only in the fragment that names an answer. A refresh that reads the page in the other way, or names another answer, replaces the text and reports [`changed`](change-detection.md#states), although the site changed nothing.
- One refresh per key runs at a time within the process.
- A background refresh takes a fetch slot and runs under `FETCH_ROUTE_DEADLINE_S`. Its failure is logged and leaves the stored page as it is. A shutdown cancels it.
- `_conditionally_revalidate` sends validators only to an extractor that has a `revalidate` method. `Crawl4aiExtractor` has none, so every refresh fetches the whole page.
- A database error during a fetch fails the whole request.

## Decision

- [The page cache is opt-in and serves only known-URL fetches](../../adr/0220-the-page-cache-is-opt-in.md)
- [A cache key describes the stored content](../../adr/0221-a-cache-key-describes-the-stored-content.md)
- [A stored page does not skip the policy checks](../../adr/0222-a-stored-page-does-not-skip-the-policy-checks.md)
- [Only content and removals are stored](../../adr/0223-only-content-and-removals-are-stored.md)
- [Cache retention is absolute](../../adr/0224-cache-retention-is-absolute.md)
- [Stale pages are returned only on request](../../adr/0225-stale-pages-are-returned-only-on-request.md)
- [One refresh per cache key](../../adr/0226-one-refresh-per-cache-key.md)
- [A refresh fetches the whole page](../../adr/0227-a-refresh-fetches-the-whole-page.md)
- [An unreadable cache database is set aside](../../adr/0228-an-unreadable-cache-database-is-set-aside.md)
- [A requested page and a site crawler have two identities](../../adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
