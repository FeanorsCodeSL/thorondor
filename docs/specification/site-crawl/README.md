# Site crawl
[System specification](../README.md)

How Thorondor maps and crawls one site within limits. Read this page before you change the crawl scope, robots or sitemap handling, or politeness. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- The traversal of one site that a map and a crawl share: discovery, admission, page order, limits and the outcome.
- The robots policy, the sitemap reader and the spacing of requests to one host.

It does not own the fields, status codes and error bodies of the routes and tools ([Agent interface](../agent-interface/README.md)), the check of a target address ([URL safety](../url-safety/README.md)), the result of one page ([Page fetch](../page-fetch/README.md)) or the names and defaults of the environment variables ([Deployment](../deployment/README.md)).

## How it behaves

- A map and a crawl read the site live, inside the request. Both run [one traversal](site-map.md): the seed first, then sitemaps, optional search results and page links fetched concurrently within `CRAWL_CONCURRENCY` and committed in deterministic frontier order.
- A map returns URL records. A [bounded crawl](bounded-crawl.md) returns the same records and one typed result per page.
- Every URL passes one [admission policy](crawl-scope.md). By default it keeps the traversal in the origin and directory of the seed's final URL.
- Every admitted URL also passes the [robots policy](robots-policy.md) of its origin. No request field turns it off. Fetching `/robots.txt` sends `check_robots_txt` `false` to Crawl4AI while keeping `CRAWLER_USER_AGENT`.
- [Sitemaps](sitemaps.md) supply URLs in a fixed order, within limits on documents, bytes and entries.
- Requests to one host are [spaced](politeness.md) at actual dispatch time inside Crawl4AI's concurrency slots, and an answer of 403 or 429 starts a cooldown for that host.

## Where to change it

| Change | Start in |
|---|---|
| Order of discovery, page limit, outcome, response budgets | `orchestrator/site_pipeline.py` |
| Which URLs are admitted, URL states and their reasons | `orchestrator/crawl_policy.py` |
| Robots parsing, matching or snapshot lifetime | `orchestrator/robots_policy.py` |
| Sitemap parsing or the order of its entries | `orchestrator/sitemap_policy.py` |
| Spacing, `Retry-After` or cooldown | `orchestrator/politeness.py` |

The runtime wires these parts in `build_deps_from_settings` of `orchestrator/pipeline_seams.py`, which [Engineering](../engineering/README.md) owns.

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Site map](site-map.md) | `orchestrator/site_pipeline.py` | `orchestrator/tests/test_site_pipeline.py`, `orchestrator/tests/test_site_search.py`, `orchestrator/tests/test_page_text.py` |
| [Crawl scope](crawl-scope.md) | `orchestrator/crawl_policy.py` | `orchestrator/tests/test_crawl_policy.py` |
| [Bounded crawl](bounded-crawl.md) | `orchestrator/site_pipeline.py` | `orchestrator/tests/test_site_pipeline.py` |
| [Robots policy](robots-policy.md) | `orchestrator/robots_policy.py`, `orchestrator/site_pipeline.py` | `orchestrator/tests/test_robots_policy.py`, `orchestrator/tests/test_site_pipeline.py`, `orchestrator/tests/test_request_identity.py` |
| [Sitemaps](sitemaps.md) | `orchestrator/sitemap_policy.py`, `orchestrator/site_pipeline.py` | `orchestrator/tests/test_sitemap_policy.py`, `orchestrator/tests/test_site_pipeline.py` |
| [Politeness](politeness.md) | `orchestrator/politeness.py` | `orchestrator/tests/test_politeness.py` |

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A traversal enters a parent path or a subdomain of its seed only when the request opts in | Map a seed inside a directory: a link to a parent path has the reason `outside_seed_path` | `test_parent_path_and_subdomain_are_explicit_opt_ins` in `orchestrator/tests/test_crawl_policy.py` |
| An unsafe seed is never requested | Map `http://127.0.0.1/`: the outcome is `unsafe_seed` | `test_unsafe_seed_fails_without_target_dispatch` in `orchestrator/tests/test_site_pipeline.py` |
| A page that redirects out of scope is neither returned nor followed | Crawl a site with such a link: its record is `failed` with the reason `outside_origin` | `test_non_seed_redirect_outside_scope_is_not_returned_or_traversed` in `orchestrator/tests/test_site_pipeline.py` |
| Every link of a page is followed, those of the site first | Map `https://docs.searxng.org/` with `sitemap` `skip`: more than 50 of its own pages get a record | `test_map_finds_every_link_of_a_page_and_the_links_of_the_site_first` in `orchestrator/tests/test_page_text.py` |
| Slow sitemaps leave time for the pages | Crawl `https://kubernetes.io/docs/concepts/workloads/` with `max_pages` `5`: it returns pages before its deadline | `test_slow_sitemaps_leave_time_for_the_pages` in `orchestrator/tests/test_site_pipeline.py` |
| Addresses out of scope never take the place of pages | Map `https://nginx.org/en/docs/`, whose sitemap lists `http` addresses: its own pages come first | `test_addresses_out_of_scope_do_not_take_the_place_of_pages` in `orchestrator/tests/test_site_pipeline.py` |
| A robots answer of 5xx refuses the origin, and one of 4xx allows it | Read `stats.robots_state` of a map | `test_robots_http_states_fail_open_for_4xx_and_closed_for_5xx` in `orchestrator/tests/test_robots_policy.py` |
| A failed page counts against the page limit | Map with `max_pages` `2` and a first link that fails: the second link is `cancelled` with reason `page_limit_reached` | `test_failed_page_attempts_consume_the_page_limit` in `orchestrator/tests/test_site_pipeline.py` |
| Concurrent page fetches stay within `CRAWL_CONCURRENCY` and `max_pages` and commit results and links in deterministic frontier order | Crawl multiple queued pages with staggered delays and reverse completion order | `test_site_crawl_runs_page_fetches_concurrently_within_crawl_concurrency_and_max_pages`, `test_concurrent_crawl_commits_results_and_links_deterministically_under_reverse_completion`, `test_concurrent_duplicate_final_url_redirect_emits_one_result_without_clobbering_target` in `orchestrator/tests/test_site_pipeline.py` |
| Fetching `/robots.txt` keeps `CRAWLER_USER_AGENT` and sends `check_robots_txt` `false` | Inspect payloads sent to Crawl4AI during a map or crawl with `CRAWL_RESPECT_ROBOTS_TXT=true` | `test_robots_txt_fetches_without_crawl4ai_robots_self_check_and_keeps_crawler_agent` in `orchestrator/tests/test_request_identity.py` |
| A cooldown is never shortened by a request that already waits and is honored at dispatch time under slot contention | Run the proving tests | `test_host_politeness_does_not_shorten_cooldown_added_during_wait` and `test_dispatch_time_politeness_under_slot_contention_honors_concurrent_429_cooldown` in `orchestrator/tests/test_politeness.py` |

## Surface

This capability has no entry point of its own. The [Agent interface](../agent-interface/README.md) lists the ones that reach it: `POST /v1/map` and `web_map`, `POST /v1/crawl` and `web_crawl`.

## Architectural decisions

- [Map and crawl share one admission policy](../../adr/0312-map-and-crawl-share-one-admission-policy.md)
- [The default scope is the origin and directory of the seed's final URL](../../adr/0313-default-scope-is-the-seed-directory.md)
- [Path filters are globs, not regular expressions](../../adr/0314-path-filters-are-globs.md)
- [Discovery combines sitemaps and links, and search is optional](../../adr/0315-discovery-combines-sitemaps-and-links.md)
- [Sitemap `lastmod` is modification data that is not trusted](../../adr/0316-sitemap-lastmod-is-untrusted-modification-data.md)
- [The robots policy is first-party and refuses an unreachable origin](../../adr/0317-first-party-robots-policy.md)
- [An unreachable robots snapshot lasts at most 60 seconds](../../adr/0318-unreachable-robots-snapshots-last-sixty-seconds.md)
- [A block starts a cooldown, never an evasion](../../adr/0319-blocks-start-a-cooldown.md)

## Topics

- [Site map](site-map.md): the traversal, the URL records and the outcome of a map or crawl.
- [Crawl scope](crawl-scope.md): which URLs are admitted, and the reason given for the others.
- [Bounded crawl](bounded-crawl.md): the page results of a crawl and their budget.
- [Robots policy](robots-policy.md): how a robots file is read, matched and kept.
- [Sitemaps](sitemaps.md): where sitemaps are found, and how they are read and ordered.
- [Politeness](politeness.md): the spacing and the cooldown of requests to one host.
