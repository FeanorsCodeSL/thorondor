# Final-URL check
[URL safety](README.md) · [System specification](../README.md)

What the orchestrator does with the URL that Crawl4AI reports after a fetch. This page owns the check of a final URL that differs from the requested one, in every place that runs it. Read it before you change redirects, `orchestrator/clients/crawl4ai_client.py` or the reuse of a cached page.

## Flow

1. `Crawl4aiExtractor` takes the final URL from the field `redirected_url` of the crawler's result, then from `url`, then from the requested URL.
2. A final URL of more than 8,192 UTF-8 bytes makes the result `malformed_upstream_response`.
3. When the final URL differs from the requested URL, `_has_unsafe_final_url` applies the operator's [domain lists](domain-lists.md) and the [address policy](address-policy.md) to it. For the result page of the [browser backup](../search/browser-backup.md) it applies the address policy alone.
4. If the final URL is refused, or the check itself fails, the outcome is `unsafe_redirect`, and the page is not accepted as content. This decision comes before every other classification of the page, and the log gets a warning with the requested URL without its query string.

Search, fetch, map and crawl all read pages through this client, `robots.txt` files and sitemaps included.

## Further checks

- **Machine-readable address.** The check also runs on the final URL of a [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses). A refused one gives no page, and the normal page is read. An accepted one is not reported: `final_url` is the requested URL, whose check ran before the fetch.
- **Map and crawl.** `_fetch_target` in `orchestrator/site_pipeline.py` checks the reported final URL again. A seed that ends at a refused URL gives the operation the outcome `unsafe_redirect`. The [Site crawl](../site-crawl/README.md) rules on scope and robots then apply to an accepted final URL.
- **Page cache.** Before a stored page is served, `_cached_fetch_one` in `orchestrator/fetch_pipeline.py` checks its final URL again when it differs from the requested one. If the URL is refused, the entry is deleted, the page is fetched again and the cache reason is `cached_final_url_policy`. [Page fetch](../page-fetch/README.md) owns the other cache rules.

## Limits

- The check reads the answer of the crawler, so it decides what the orchestrator accepts. The connections of the fetch, redirects included, are made by Crawl4AI under its own address rule, which [Deployment](../deployment/README.md) describes.
- In a search, a page with the outcome `unsafe_redirect` counts in `stats.urls_crawled_failed` and gives no passage.

## Decision

[Check the final URL after the fetch instead of probing redirects first](../../adr/0507-check-the-final-url-after-the-fetch.md)
