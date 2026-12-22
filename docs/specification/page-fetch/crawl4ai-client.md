# Crawl4AI client
[Page fetch](README.md) · [System specification](../README.md)

How a page is requested from Crawl4AI: the request, the crawler identity, the crawl slots, the batch deadline and the robots flag. Read this page before you change `orchestrator/clients/crawl4ai_client.py` or a `CRAWL_*` variable. Search, known-URL fetch, site map and site crawl all fetch pages through this client.

`Crawl4aiExtractor` sends one `POST <CRAWL4AI_URL>/crawl` per URL. The request holds the exact URL, the browser user agent from `CRAWLER_USER_AGENT`, `cache_mode` `bypass`, `stream` `false`, `check_robots_txt` from `CRAWL_RESPECT_ROBOTS_TXT`, and `page_timeout`, the time in milliseconds that the browser may take. It carries the request ID, and a bearer token when `CRAWL4AI_API_KEY` has a value. The orchestrator sends nothing to the target site itself. The networks between the services belong to [URL safety](../url-safety/README.md), and the defaults of the variables to [Deployment](../deployment/README.md).

## Flow

1. `fetch` starts one task per URL.
2. Each task takes a slot of the URL's host, then a process-wide slot. With less than two seconds left until the batch deadline, it ends as `capacity_unavailable` and sends nothing.
3. The task sends the request and reads the answer up to `MAX_CRAWL_RESPONSE_BYTES`. `page_timeout` is the smaller of `CRAWL_PAGE_TIMEOUT_S` and the time left minus one second.
4. It takes the first page of the answer and the final URL from `redirected_url`, else `url`, else the requested URL.
5. When the final URL differs from the requested one, the URL check runs on it.
6. The page is classified into one [outcome](fetch-outcomes.md).
7. After `CRAWL_TIMEOUT_S`, `fetch` cancels the tasks that still run. A URL that was sent ends as `upstream_timeout`, and one that still waited for a slot as `capacity_unavailable`. The finished pages are kept.

An unexpected error in one task becomes `local_processing_failure` for that URL and is logged with the redacted URL.

## Limits

- `CRAWL_CONCURRENCY` is the number of slots for the whole process, and `CRAWL_PER_HOST_CONCURRENCY` the number per host name. Every operation shares them.
- A task waits for its slots until the batch deadline. While it waits for its host, it holds no process slot, so other hosts are read meanwhile. `ADMISSION_WAIT_S` does not apply here; it belongs to [whole requests](../agent-interface/request-limits.md).
- `CRAWL_TIMEOUT_S` limits the whole batch, not each URL. No caller adds a deadline of its own to the page stage.
- `MAX_CRAWL_RESPONSE_BYTES` limits the answer for one URL, which repeats the page in several forms. [Capabilities and content limits](capabilities-and-content-limits.md#limits) has the limit of the page itself.
- The robots flag only tells Crawl4AI to check. Site map and site crawl apply the robots rules themselves, as [Site crawl](../site-crawl/README.md) describes.
- A fetch request has no field for headers, cookies, a user agent or a script, so a caller cannot add one to the request.
- The request does not depend on the requested [capabilities](capabilities-and-content-limits.md).

## Decision

- [Crawl4AI fetches every page](../../adr/0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [One configured crawler identity](../../adr/0202-one-configured-crawler-identity.md)
- [A fetch asks Crawl4AI to check robots rules](../../adr/0204-a-fetch-asks-crawl4ai-to-check-robots-rules.md)
- [A page waits for its slots until the batch deadline](../../adr/0236-a-page-waits-for-its-slots-until-the-batch-deadline.md)
