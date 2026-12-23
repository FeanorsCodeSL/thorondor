# Crawl4AI client
[Page fetch](README.md) · [System specification](../README.md)

How a page is requested from Crawl4AI: the request, its two identities, the machine-readable addresses of some sites, the crawl slots and the batch deadline. Read this page before you change `orchestrator/clients/crawl4ai_client.py`, `orchestrator/site_addresses.py` or a `CRAWL_*` variable. Search, known-URL fetch, site map and site crawl all fetch pages through this client, and the [browser backup](../search/browser-backup.md) opens the result page of DuckDuckGo with it.

`Crawl4aiExtractor` sends one `POST <CRAWL4AI_URL>/crawl` per URL. The request holds the exact URL, or a [machine-readable address](#machine-readable-addresses) for it, `cache_mode` `bypass`, `stream` `false`, `page_timeout`, the time in milliseconds that the browser may take, the pages of one [browser session](#browser-session), and the user agent and `check_robots_txt` of its [identity](#identities). It carries the request ID, and a bearer token when `CRAWL4AI_API_KEY` has a value. The orchestrator sends nothing to the target site itself. The networks between the services belong to [URL safety](../url-safety/README.md), and the defaults of the variables to [Deployment](../deployment/README.md).

## Identities

The caller of `fetch` passes `FetchOptions` from `orchestrator/types.py`. Its field `identity` has no default:

| `FetchIdentity` | Used for | User agent | `check_robots_txt` |
|---|---|---|---|
| `REQUESTED_PAGE` | The pages of a search and of a known-URL fetch, the result page of the browser backup, and every page of `extract` | None is named. Crawl4AI sends its [default](../deployment/upstream-components.md#crawl4ai), the name of an ordinary Chrome | `false` |
| `SITE_CRAWLER` | The pages of a site map and a site crawl, and the `robots.txt` and sitemap files they read | `CRAWLER_USER_AGENT` | `options.check_robots_txt` when set, otherwise `CRAWL_RESPECT_ROBOTS_TXT` (`robots.txt` passes `check_robots_txt=False`) |

- With `check_robots_txt` `true`, Crawl4AI refuses a page that `robots.txt` forbids before it opens it, and the outcome is `robots_refused`. Site map and site crawl also apply the robots rules themselves, as [Robots policy](../site-crawl/robots-policy.md) describes.
- Thorondor makes up and rotates no user agent, and uses no proxy pool. A fetch request has no field for headers, cookies, a user agent or a script, so a caller cannot add one.

The other optional fields of `FetchOptions` control page timing, machine-readable addresses, robots-check overrides and pre-dispatch waits:

- `settle_s` is sent as `delay_before_return_html`: the seconds that Crawl4AI waits after the page has loaded and before it reads it. It is `REQUESTED_PAGE_SETTLE_S`, one second, for the pages of a search and of a fetch, because some pages add their text only after they have loaded, and two seconds for the browser backup. A site map, a site crawl and a machine-readable address do not wait, so a page of a crawl can lack such text.
- `allow_site_api` permits the [machine-readable addresses](#machine-readable-addresses), and is `false` by default.
- `check_robots_txt` (`bool | None`, default `None`) overrides the default `check_robots_txt` boolean sent in `CrawlerRunConfig` when not `None`. Site operations pass `check_robots_txt=False` when fetching `/robots.txt` while keeping `SITE_CRAWLER` identity.
- `before_dispatch` is an optional asynchronous callback `(url) -> Awaitable[None]` that runs inside both the per-host and process-wide concurrency slots right before the HTTP request to Crawl4AI is sent. Site map and site crawl pass host-politeness waiting here so pacing and `403`/`429` cooldowns take effect at actual dispatch time.
- `after_dispatch` is an optional synchronous callback `(outcome) -> None` that runs inside the same concurrency slots right after the Crawl4AI response is classified, before releasing the slots. Site map and site crawl record `403`/`429` cooldowns here so the next waiting request for that host sees the cooldown immediately when it enters `before_dispatch`.

## Browser session

- Crawl4AI keeps one browser for each identity and opens the pages in one session of it, which holds cookies and what sites store. `PAGES_PER_BROWSER_SESSION` in `orchestrator/clients/crawl4ai_client.py` is sent as `max_pages_before_recycle`: after 25 pages the next ones get a new session, and the old one closes with its last open page.
- A site can leave a service worker in the session. It keeps a browser process of about 30 threads until the session closes, however long it is idle. Without the renewal these processes add up to the [process limit](../deployment/compose-stacks.md#container-limits) of the container. Every page then fails with `Target crashed`, while the health check of Crawl4AI still answers.
- The limit of 2,048 has room for twelve open pages, and for both browsers with a service worker of each of their 25 pages.

## Machine-readable addresses

Some sites refuse programs on their normal pages, or surround the text with much else, and offer the same text at an address for programs. `site_address_for` in `orchestrator/site_addresses.py` maps a requested page to that address, and `read_site_answer` builds the page from the JSON answer:

| Requested page | Read instead | Markdown of the page |
|---|---|---|
| `/questions/<id>` or `/q/<id>` on a Stack Exchange site | `/questions/<id>` of the Stack Exchange API | The title, the question and up to five answers |
| `/a/<id>` on a Stack Exchange site | `/answers/<id>` of the same API, which names the question, then `/questions/<id>` | The same, with that answer first |
| `https://github.com/<owner>/<repository>` | `/repos/<owner>/<repository>/readme` of the GitHub API | The README in the format it is written in |

- The Stack Exchange sites are Stack Overflow, Super User, Server Fault, Ask Ubuntu, MathOverflow (`STACK_EXCHANGE_SITES`) and every `<name>.stackexchange.com`. `www.` may precede each host.
- The order of the answers is: the one that the address names, the accepted one, then by score. A question address names an answer with `/questions/<id>/<slug>/<answer id>` or with a fragment that is a number. The second number of `/q/<id>/<n>` and `/a/<id>/<n>` names a user and is ignored. A heading above each answer gives its score and says which one is accepted.
- Every other address is read as usual, among them a tag, a user, an issue or a file, another host or port, an address with credentials, and a GitHub page whose first path segment is in `GITHUB_NAMES_WITHOUT_REPOSITORIES`.
- Line ends become `\n`. The Stack Exchange texts lose the one level of HTML entities that the API adds.

**When.** `allow_site_api` must be `true` and the identity `REQUESTED_PAGE`. A search always permits it. A known-URL fetch permits it when the request has the capability `markdown` and not `raw_html`. Site map and site crawl never do.

**How.** The address goes through Crawl4AI with the request above, in the slots that the page already holds, one attempt for each address. The address must pass the [URL check](../url-safety/README.md) before it is sent, and so must the final URL after a redirect. All requests for one page together end at half of the time that the page has left when it gets its slots, and at least three seconds before the batch deadline. With less than five seconds left, none is sent.

**Result.** The outcome is `content` with `retrieval_method` `site_api`. `final_url` and the address of the page are the requested URL, unchanged. The page has no HTML, no links and no metadata, and `status_code`, `content_type` and the response headers are empty, because they would describe the answer of the API. The text is untrusted like that of any page, and Thorondor opens no URL that the answer names.

**Otherwise the normal page is read**, with its usual outcome: when the URL check refuses the address, the request fails, is refused or takes too long, the free allowance is used up, the question is deleted, the repository has no README, or the README is not UTF-8 text.

## Flow

1. `fetch` starts one task per URL.
2. Each task takes a slot of the URL's host, then a process-wide slot. With less than two seconds plus `settle_s` left until the batch deadline, it ends as `capacity_unavailable` and sends nothing.
3. A page with a [machine-readable address](#machine-readable-addresses) is read there first. When that gives a page, the task ends; otherwise it goes on with the requested URL and the time that is left.
4. When `options.before_dispatch` is set, the task awaits it while holding its slots and rechecks that at least two seconds plus `settle_s` remain before dispatching.
5. The task sends the request and reads the answer up to `MAX_CRAWL_RESPONSE_BYTES`. `page_timeout` is the smaller of `CRAWL_PAGE_TIMEOUT_S` and the time left minus `settle_s` minus one second.
6. It takes the first page of the answer and the final URL from `redirected_url`, else `url`, else the requested URL. The HTML of the page is `html`, the page as the browser rendered it, or `cleaned_html` when `html` is empty. `fit_html` is not used, because Crawl4AI shortens it.
7. When the final URL differs from the requested one, the URL check runs on it.
8. The page is classified into one [outcome](fetch-outcomes.md).
9. After `CRAWL_TIMEOUT_S`, `fetch` cancels the tasks that still run. A URL that was sent ends as `upstream_timeout`, and one that still waited for a slot as `capacity_unavailable`. The finished pages are kept.

An unexpected error in one task becomes `local_processing_failure` for that URL and is logged with the redacted URL.

## Limits

- `CRAWL_CONCURRENCY` is the number of slots for the whole process, and `CRAWL_PER_HOST_CONCURRENCY` the number per host name. Every operation shares them, except the browser backup, whose own client has one slot.
- A task waits for its slots until the batch deadline. While it waits for its host, it holds no process slot, so other hosts are read meanwhile. `ADMISSION_WAIT_S` does not apply here; it belongs to [whole requests](../agent-interface/request-limits.md).
- `CRAWL_TIMEOUT_S` limits the whole batch, not each URL. No caller adds a deadline of its own to the page stage.
- `MAX_CRAWL_RESPONSE_BYTES` limits the answer for one URL, which repeats the page in several forms. [Capabilities and content limits](capabilities-and-content-limits.md#limits) has the limit of the page itself.
- The request does not depend on the requested [capabilities](capabilities-and-content-limits.md), except that they decide whether a machine-readable address is read.
- The [free allowances](../deployment/upstream-components.md#site-interfaces) of the Stack Exchange API and the GitHub API belong to the public IP address of the deployment. Thorondor sends no key and keeps no memory of a used-up allowance or of a requested pause, so until the allowance returns, each further page costs one failed request before its normal page is read.

## Decision

- [Crawl4AI fetches every page](../../adr/0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [A page waits for its slots until the batch deadline](../../adr/0236-a-page-waits-for-its-slots-until-the-batch-deadline.md)
- [A requested page and a site crawler have two identities](../../adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
- [Some sites are read at their machine-readable address](../../adr/0239-some-sites-are-read-at-their-machine-readable-address.md)
- [A browser session ends after 25 pages](../../adr/0240-a-browser-session-ends-after-25-pages.md)
- [The text of a page comes from its rendered HTML](../../adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)
