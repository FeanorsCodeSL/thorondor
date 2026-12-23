# Bounded crawl
[Site crawl](README.md) · [System specification](../README.md)

What a synchronous crawl adds to the [site map](site-map.md) traversal: one typed result per page and its own limits. `run_crawl` in `orchestrator/site_pipeline.py` runs it.

## Flow

1. The traversal runs with the capabilities of the request plus `markdown`, `javascript`, `links` and `metadata`, which it needs to follow links, fetching queued pages concurrently up to `min(CRAWL_CONCURRENCY, remaining page budget)`.
2. Each fetched page whose final URL is in scope is committed in deterministic launch order and becomes a result of the same type as a known-URL fetch ([Page fetch](../page-fetch/README.md)).
3. A page that fails, that is above its [size limit](../page-fetch/capabilities-and-content-limits.md#limits), or that redirects to a page already fetched or in flight, has a URL record and no result. A page that is fetched but cannot be processed has a result with the outcome `local_processing_failure`.
4. The response holds the results, the URL records, the counts and the warnings.

A crawl reads every page live.

## Limits

- Results fill at most half of `MAX_RESPONSE_BODY_BYTES`. A result that does not fit is left out, counted in `stats.results_omitted`, with the warning `result_response_budget_reached`. Its URL record stays `fetched`.
- The operation ends at `SITE_CRAWL_ROUTE_DEADLINE_S` and then returns an error and no partial results.
- At most `MAX_INFLIGHT_CRAWLS` crawls run at the same time in one process.
- The limits on pages, depth and discovered URLs are those of the [site map](site-map.md#limits).

## Decision

- [Map and crawl share one admission policy](../../adr/0312-map-and-crawl-share-one-admission-policy.md)
