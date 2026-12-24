# Site map
[Site crawl](README.md) · [System specification](../README.md)

The traversal that a map and a crawl share, the URL records it returns and its outcome. `run_map` and `run_crawl` in `orchestrator/site_pipeline.py` run it through `_SiteOperation`. A [bounded crawl](bounded-crawl.md) adds the page results.

## Flow

1. The seed passes the check of [URL safety](../url-safety/README.md). A refused seed ends the operation as `unsafe_seed`, and nothing is requested.
2. The seed page is fetched. Its final URL becomes the effective URL, which sets the origin and directory of the [crawl scope](crawl-scope.md).
3. The [robots policy](robots-policy.md) of the effective origin is read, and the effective URL passes the same admission as every other URL. If it is not admitted, the operation ends as `robots_refused` or `no_admitted_urls`.
4. Unless `sitemap` is `skip`, the [sitemaps](sitemaps.md) are read and their URLs admitted at depth 0.
5. With `include_search`, one search for `site:<host>` asks the free general sources, as step 1 of [discovery](../search/discovery-and-engines.md#flow) does, within `DISCOVERY_TIMEOUT_S` and without the off-topic check. Its URLs are admitted at depth 0.
6. Unless `sitemap` is `only`, the links of the seed page are admitted at depth 1: first all links that Crawl4AI reports as internal, then the external ones.
7. Admitted URLs are fetched in deterministic concurrent waves of up to `min(CRAWL_CONCURRENCY, remaining page budget)` total pages and at most `CRAWL_PER_HOST_CONCURRENCY` per host, wired through `ResourcePolicy.crawl_concurrency` and `ResourcePolicy.crawl_per_host_concurrency`. Each page-attempt slot is reserved synchronously before launching the wave so `max_pages` is never exceeded, and a URL refused by robots before launch does not consume a page-attempt slot. Every wave awaits all of its fetches and commits its results, same-wave redirect fallbacks and discovered links (unless `sitemap` is `only`, up to `max_depth`) in deterministic launch order before the next wave pops from the frontier.
8. The traversal ends when no queued or in-flight pages remain or `max_pages` page attempts have completed; any remaining unattempted queued URLs are cancelled with the reason `page_limit_reached`.
9. The URLs from steps 4 to 7 that the [crawl scope](crawl-scope.md) refuses, such as links to other sites, get their records in the order in which they were found, after in-scope pages so they never take the place of a page of the site in `max_discovered_urls`.

A map fetches pages for the same reason a crawl does, to find their links, and returns no page content.

## URL records

Each URL has one record with its sources (`seed`, `sitemap`, `link`, `search`), its depth and its state history. A URL found again adds its source to the record and keeps the smaller depth. A state history is one of these:

| States | Meaning |
|---|---|
| `discovered`, `filtered` | Not admitted; `reason` says why ([Crawl scope](crawl-scope.md)) |
| `discovered`, `admitted`, `queued`, `fetched` | The page was fetched |
| `discovered`, `admitted`, `queued`, `failed` | The fetch failed, or its final URL was refused; `reason` names the fetch outcome or the refusal |
| `discovered`, `admitted`, `queued`, `cancelled` | The page limit came first; unattempted queued records carry the reason `page_limit_reached` |

Links whose scheme is not `http` or `https` get no record and are counted in `stats.non_http_urls_skipped`.

## Outcome

| Outcome | When |
|---|---|
| `completed` | Every admitted URL was fetched |
| `partial` | At least one record is `failed`, or a page result is not `content` |
| `limit_reached` | `max_pages` or `max_discovered_urls` left URLs out; it takes precedence over `partial` |
| `unsafe_seed`, `robots_refused`, `no_admitted_urls` | The seed was refused in step 1 or 3 |
| `unsafe_redirect`, `robots_refused`, `rate_limited`, `upstream_timeout`, `deadline_cancelled`, `malformed_upstream_response`, `local_processing_failure` | The fetch of the seed ended with that outcome |
| `upstream_failure` | The fetch of the seed ended with any other outcome, such as a challenge page |

A redirect to a page that already has a record marks the redirecting record `failed` with the reason `duplicate_final_url`, so the outcome is `partial`.

## Limits

- `max_pages` counts every page attempt, the seed and failed pages included. Robots files and sitemaps do not count. `MAX_INTERNAL_FANOUT` lowers it, with the warning `max_pages_clamped_to_internal_fanout`.
- `max_discovered_urls` counts every record, filtered ones included. Further URLs are only counted, in `stats.discovery_limit_omitted`.
- URL records fill at most a quarter of `MAX_RESPONSE_BODY_BYTES`. A record that does not fit is left out, with the warning `url_response_budget_reached`.
- The whole operation ends at its deadline, `MAP_ROUTE_DEADLINE_S` for a map, and then returns an error and no partial map.
- At most `MAX_INFLIGHT_MAPS` maps run at the same time in one process.
- A search in step 5 that fails or gets no free source adds the warning `search_augmentation_failed`, and one with a failed engine `search_augmentation_degraded`. Neither stops the operation.

The request fields, their defaults and maxima are in [Agent interface](../agent-interface/README.md); the variables are in [Deployment](../deployment/README.md).

## Decision

- [Map and crawl share one admission policy](../../adr/0312-map-and-crawl-share-one-admission-policy.md)
- [Discovery combines sitemaps and links, and search is optional](../../adr/0315-discovery-combines-sitemaps-and-links.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md)
