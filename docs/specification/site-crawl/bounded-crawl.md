# Bounded crawl
[Site crawl](README.md) · [System specification](../README.md)

What a synchronous crawl adds to the [site map](site-map.md) traversal: one typed result per page and its own limits. `run_crawl` in `orchestrator/site_pipeline.py` runs it.

## Flow

1. The traversal runs with the capabilities of the request plus `markdown`, `javascript`, `links` and `metadata`, which it needs to follow links, fetching deterministic waves of queued pages concurrently up to `min(CRAWL_CONCURRENCY, remaining page budget)` and at most `CRAWL_PER_HOST_CONCURRENCY` per host.
2. Each completed wave commits its pages in deterministic launch order before the next wave pops from the frontier, so outcomes do not depend on network latency; each page whose final URL is in scope becomes a result of the same type as a known-URL fetch ([Page fetch](../page-fetch/README.md)), and when a page redirects to a same-wave URL whose direct fetch fails, the already-fetched redirected content is preserved on the target record.
3. A page that fails (without a same-wave redirect fallback), that is above its [size limit](../page-fetch/capabilities-and-content-limits.md#limits), or that redirects to a page already fetched or fetched in the same wave, has a URL record and no duplicate result. A page that is fetched but cannot be processed has a result with the outcome `local_processing_failure`.
4. The response holds the results, the URL records, the counts and the warnings.

A crawl reads every page live.

## Limits

- Results fill at most half of `MAX_RESPONSE_BODY_BYTES`. A result that does not fit is left out, counted in `stats.results_omitted`, with the warning `result_response_budget_reached`. Its URL record stays `fetched`.
- The operation ends at `SITE_CRAWL_ROUTE_DEADLINE_S` and then returns an error and no partial results.
- At most `MAX_INFLIGHT_CRAWLS` crawls run at the same time in one process.
- The limits on pages, depth and discovered URLs are those of the [site map](site-map.md#limits).

## Decision

- [Map and crawl share one admission policy](../../adr/0312-map-and-crawl-share-one-admission-policy.md)
