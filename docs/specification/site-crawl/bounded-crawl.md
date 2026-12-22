# Bounded crawl
[Site crawl](README.md) · [System specification](../README.md)

What a synchronous crawl adds to the [site map](site-map.md) traversal: one typed result per page, its own limits, and the boundary with a [crawl job](crawl-jobs.md). `run_crawl` in `orchestrator/site_pipeline.py` runs it.

## Flow

1. The traversal runs with the capabilities of the request plus `markdown`, `javascript`, `links` and `metadata`, which it needs to follow links.
2. Each fetched page whose final URL is in scope becomes a result of the same type as a known-URL fetch, with the structured formats the request names ([Page fetch](../page-fetch/README.md)).
3. A page that fails, that is above its [size limit](../page-fetch/capabilities-and-content-limits.md#limits), or that redirects to a page already fetched, has a URL record and no result. A page that is fetched but cannot be processed has a result with the outcome `local_processing_failure`.
4. The response holds the results, the URL records, the counts and the warnings.

A crawl reads every page live and does not use the page cache.

## Limits

- Results fill at most half of `MAX_RESPONSE_BODY_BYTES`. A result that does not fit is left out, counted in `stats.results_omitted`, with the warning `result_response_budget_reached`. Its URL record stays `fetched`.
- The operation ends at `SITE_CRAWL_ROUTE_DEADLINE_S` and then returns an error and no partial results.
- At most `MAX_INFLIGHT_CRAWLS` crawls run at the same time in one process. A running crawl job takes one of these slots.
- The limits on pages, depth and discovered URLs are those of the [site map](site-map.md#limits).

## Synchronous crawl or job

`CRAWL_SYNC_MAX_PAGES` is the page count up to which a synchronous crawl is recommended. It is only reported, as `synchronous_max_pages` in the answer to a job creation. A synchronous crawl above it is accepted, and so is a job below it. Use a job when the caller needs to poll, cancel, read partial results or survive a restart.

## Decision

[The page boundary between a synchronous crawl and a job is advice](../../adr/0307-synchronous-page-boundary-is-advice.md)
