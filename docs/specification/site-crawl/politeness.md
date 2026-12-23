# Politeness
[Site crawl](README.md) · [System specification](../README.md)

How requests to one host are spaced, and what happens after a refusal. `HostPoliteness` in `orchestrator/politeness.py` applies it to every request that a map or a crawl makes: seed, robots file, sitemap and page.

## Flow

1. A request waits until the next allowed time of its host. Requests to one host wait in turn, across all maps and crawls of the process. Through `Crawl4aiExtractor`, the wait runs via `FetchOptions.before_dispatch` inside the per-host and process-wide concurrency slots immediately before sending the HTTP request, and outcome recording runs via `FetchOptions.after_dispatch` before releasing those slots, so queued requests neither spend pacing slots early nor bypass a concurrent `403` or `429` cooldown.
2. When it starts, the next allowed time of the host becomes now, plus the larger of `SITE_DEFAULT_DELAY_S` and the `Crawl-delay` of the [robots policy](robots-policy.md), plus jitter. The jitter is a fixed share of `SITE_MAX_JITTER_S` that depends only on the host name.
3. When the answer is 403 or 429, the host enters a cooldown. The cooldown lasts 2 seconds after the first refusal and doubles with each further one. A longer `Retry-After`, given as seconds or as an HTTP date, replaces it. `SITE_MAX_COOLDOWN_S` caps both.
4. An answer from 200 to 399 resets the count of refusals. Any other answer leaves it.

## Limits

- The refused request is not repeated in the same operation, and the request identity does not change after a refusal.
- The wait counts against the deadline of the operation. A `Crawl-delay` or cooldown longer than the time left ends a map or a synchronous crawl with a deadline error.
- `Crawl-delay` takes effect from the first sitemap or page request after the robots file is read. The seed and the robots file use `SITE_DEFAULT_DELAY_S`.
- A host is a name without its port. The state lives in memory, is lost at a restart and is dropped for an idle host.
- Searches and known-URL fetches do not use this spacing. Their limits are in [Page fetch](../page-fetch/README.md).

## Decision

[A block starts a cooldown, never an evasion](../../adr/0319-blocks-start-a-cooldown.md)
