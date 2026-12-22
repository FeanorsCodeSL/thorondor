# Research: reading web pages reliably

- **Date:** 2026-12-22
- **Question:** Should Thorondor keep, complement or replace Crawl4AI to read single pages and small batches, why do page reads fail today, and is "plain HTTP first, browser only when needed" supported by evidence?

External facts were read on 2026-12-22 at the source given in brackets. Repository facts are given as `path:Lx-Ly`. No Thorondor or Crawl4AI instance was started: statements about their behavior come from reading the source, and statements marked *estimate* come from the small sample described in [The sample](#the-sample).

## Key findings

1. **Recommendation: keep Crawl4AI, upgrade it to 0.9.6, give its container a memory limit, and put a plain HTTP fetch in front of it.** The browser then runs only when a page needs it. No self-hosted alternative is clearly better at reading pages, and each one costs a new client, new isolation work or a license problem.
2. **A large part of the failures is probably caused by Thorondor's own handling, not by the sites.**
   - `MAX_CONTENT_BYTES` (262,144) is compared with Markdown, cleaned HTML and raw HTML added together, even when the caller asked only for Markdown (`orchestrator/clients/crawl4ai_client.py:L554-L561`, `L626`). In the sample, the raw HTML alone was over the limit for 26 of 62 readable HTML pages, and the three together for about 36 of 62 (*estimate*). Such a page becomes `content_too_large` and no text is returned.
   - With the pinned version, a robots refusal, an anti-bot block, a `403` and a navigation error all reach the caller as the same retryable `upstream_failure` with status `500` (finding 4).
   - The word `captcha` anywhere in the first 16,384 characters of Markdown plus HTML turns a page into `challenge` (`crawl4ai_client.py:L35-L43`, `_is_challenge`). In the sample this would reject 4 of 62 readable HTML pages (*estimate*).
3. **Memory: 93 to 95 % does matter, because Crawl4AI is reading the host, not its container.** Without a container limit its check falls back to host memory. At 95 % or more it refuses to start a browser and the page fails. Between 80 and 95 % it closes idle browsers after 30 seconds, so most reads pay for a browser start inside the 15-second deadline. A container memory limit fixes the reading. Details in [Memory](#memory-behavior-of-crawl4ai).
4. **The pinned image is 0.9.2 (2026-07-15); the newest stable is 0.9.6 (2026-11-20).** Digest: `unclecode/crawl4ai@sha256:4603d7c4d69769673dfa1214fa9abbcac2a874d4d9af07d784782af528b65c68` [C1]. The fields Thorondor sends are still accepted. From 0.9.3 a failed page returns `200` with `success: false`, the site's status and a reason, instead of an API `500` [C2]. The client must be changed to use them.
5. **Plain HTTP first is well supported.** In an independent copy of Firecrawl's benchmark, plain HTTP requests succeeded on 50.6 % of a hard set, Crawl4AI on 58.0 % and bare Playwright on 39.5 % [H1]. In the sample, a plain request with an honest identity returned usable text for 75 of 93 requested pages, median 0.42 s. Only one page (YouTube) clearly needed JavaScript.
6. **Blocking by sites is real but smaller than it looks.** In the sample, 11 of 93 pages answered with a challenge or a refusal. Published studies put the cost of an AI-bot identity at about 5 points on the general web and 30 to 36 points on news publishers, and headless detection at about 15 % of top sites. A home address rescues only 7 to 11 % of the sites that block a datacenter [B1][B2].
7. **An honest identity cannot be "verified" cheaply.** Cloudflare verifies organizations, not individuals who run a bot for themselves [B5], and a signing key cannot be shipped inside a self-hosted product.
8. **For the pages that stay blocked, use the site's own API or a paid reader.** Exa and Firecrawl cost about $1 per 1,000 pages, Tavily $1.60, Jina about $0.25 to $0.50.

## Constraints, options, and trade-offs

### Why page reads fail today

Ordered by expected effect. "Share" is the share of the sample, not of production traffic.

| Cause | Evidence | Share | Fix |
|---|---|---|---|
| Size limit counts three copies of the page | `crawl4ai_client.py:L554-L561`, `L626`; ADR 0208, replaced by [0237](../../../docs/adr/0237-the-size-limit-counts-what-is-returned.md) | 42 to 58 % of readable HTML pages (*estimate*) | Apply the limit to what is returned. Keep a separate, larger limit for HTML that is read and discarded. At 1,048,576 bytes, 5 of 62 stay over |
| Site challenge or refusal | Sample: 7 Cloudflare challenges, 4 refusals | 12 % | Site APIs, optional paid reader, clear outcome for the agent |
| Memory check reads host memory | [Memory](#memory-behavior-of-crawl4ai) | Not measured. All browser starts while the host is at 95 % or more | Container memory limit |
| Browser start inside the deadline | Same section; `CRAWL_TIMEOUT_S=15`, `.env.example:L114-L119` | Not measured | HTTP first; memory limit |
| `captcha` in ordinary text or markup | `crawl4ai_client.py:L35-L43` | 6 % of readable HTML pages (*estimate*) | Match vendor markers together with a `403`, `429` or `503`, or with very little text |
| Robots rules | Exact-token evaluation for `ThorondorBot` | 4 % (The Register, Reddit, Reuters, LinkedIn) | Policy decision, see [Identity and robots](#identity-and-robots) |
| Short documents are treated as blocks | Crawl4AI marks a page under 5,000 bytes with fewer than 50 visible characters as blocked [C5]. Thorondor reads `robots.txt` through the same route, and an unreachable `robots.txt` refuses the whole site (`orchestrator/robots_policy.py`, `from_http`) | 2 of about 90 robots files: one `200` with 33 characters, one `404` with 42 | Fetch `robots.txt` and sitemaps with plain HTTP |
| PDF | The request never selects Crawl4AI's PDF strategy (`crawl4ai_client.py:L248-L263`) | Not measured | Plain HTTP plus a PDF text extractor, as a separate change |

`robots_refused` can never be returned by a live read today: the client looks for a `robots_denied` key (`crawl4ai_client.py:L499-L501`) that Crawl4AI does not emit. Crawl4AI reports `error_message: "Access denied by robots.txt"` and the header `X-Robots-Status` [C4].

### Crawl4AI: pinned version against newest

| | Pinned | Newest stable |
|---|---|---|
| Version, date | 0.9.2, 2026-07-15 | 0.9.6, 2026-11-20 |
| Commit | `7e801521428ee12509994d39151006f64055ebe3` | `7fc14a5a715636cebb0cb1620be55b292f3db910` |
| Digest | `sha256:bd36741e…7690` | `sha256:4603d7c4…5c68` |
| Compressed size, amd64 | 1,623 MB | 2,327 MB |

Intermediate releases: 0.9.3 (2026-08-31), 0.9.4 (2026-09-23), 0.9.5 (2026-10-14) [C1]. The repository is active; since 0.9.6 `main` has only documentation and CI commits. License: Apache-2.0 with an attribution requirement [C6].

Changes that matter here [C2]:

- **0.9.3:** a failed page is returned as a result instead of an API `500`. Default time limit per request changes from none to 300 s.
- **0.9.4:** corrected robots wildcard rules (`Disallow: /*?` no longer blocks a whole site). Browsers are recycled after 200 pages. The always-ready browser now matches default requests.
- **0.9.5:** TLS certificates are verified, so sites with a broken certificate now fail. JavaScript `wait_for` and custom regular expressions in requests are refused with `400`. Better handling of `noscript` content.
- **0.9.6:** a separate browser context for each caller. Dead pooled browsers are replaced. Full Chromium instead of the headless shell. Unknown `browser_mode` and Markdown options are refused. The monitor needs an admin token.
- **Authentication:** unchanged since 0.9.0 (`CRAWL4AI_API_TOKEN`, bearer).
- **Security:** 25 published advisories are fixed between 0.9.3 and 0.9.6, at least 7 of them rated high [C3]. This alone justifies the upgrade.

Known problems of 0.9.6: outdated Debian packages and an old PyJWT in the image (#2722, fix in open PR #2742) and the host-memory reading (#2123, open) [C7].

### Memory behavior of Crawl4AI

| Host or container memory in use | What the pool does |
|---|---|
| Up to 60 % | Idle browsers close after 300 s, or 600 s if used often |
| Over 60 % | 60 s and 300 s |
| Over 80 % | 30 s and 120 s |
| 95 % or more | A **new** browser is refused with `MemoryError`; `/crawl` answers `500`. A browser that is already open keeps working |

- **Where:** threshold in `deploy/docker/config.yml` (`memory_threshold_percent: 95.0`), logic in `deploy/docker/crawler_pool.py` L21, L106-L109 and L162-L170 at v0.9.2 [C8]. No environment variable changes the threshold; it needs a mounted `config.yml`.
- **Which memory:** `get_container_memory_percent()` reads the cgroup files. Without a limit, cgroup v2 reports `max`, the conversion to a number fails, and the function silently returns host memory (`deploy/docker/utils.py` L411-L434) [C9]. Upstream issue #2123 describes this and is open.
- **Why the host looks full:** `psutil` computes `(total - available) / total` [C10], and the ZFS cache is not counted as available memory [C11]. The memory can be reclaimed, but Crawl4AI cannot know that.
- **Thorondor sets no limit** for `crawl4ai` (`docker-compose.yml:L178-L208`). Upstream's own Compose file sets 4 GB, with 1 GB reserved [C12].
- **The always-ready browser is not used.** Browsers are pooled by configuration, and Thorondor's `user_agent` makes a different configuration from the default one. The first read after an idle period therefore always starts a browser.
- **The batch dispatcher is not involved.** `MemoryAdaptiveDispatcher` waits up to 600 s under memory pressure, but it runs only for requests with several URLs. Thorondor sends one URL per request.

**Would 93 to 95 % make it refuse or delay pages? Yes:** delay below 95 %, refusal from 95 %. Set `mem_limit: 4g` as a starting value and measure. The cgroup counter includes page cache and `tmpfs` [C13], and this service has a 1 GB `shm` and several `tmpfs` mounts.

### Self-hosted alternatives

Image sizes are compressed amd64 sizes from the registry manifests. "HTTP API" means a call that takes a URL and returns page content.

| Option | Maintained | License | Image | HTTP API | Against Crawl4AI for this use |
|---|---|---|---|---|---|
| **Crawl4AI 0.9.6** | 0.9.6, 2026-11-20 | Apache-2.0 plus attribution | 2,327 MB | Yes | Already integrated. Heavy image |
| **Plain HTTP plus trafilatura** | trafilatura 2.4.0, 2026-11-23 [A1] | Apache-2.0 | None | In process | Fast and light. No JavaScript. Needs address checks at connect time |
| Firecrawl self-hosted | 2.11.0, 2026-06-19; active [A2] | AGPL-3.0 | About 1,050 MB plus Redis, RabbitMQ and FoundationDB | Yes | Compose limits of 8 GB (API) and 4 GB (browser). The stronger fetch engine is not included. No better recall [H2] |
| Crawlee for Python | 1.11.9, 2026-12-22 [A3] | Apache-2.0 | Library | No | Has a tested HTTP-or-browser switch, but Thorondor would own the browser service |
| Playwright server | 1.66.1, 2026-12-18 | Apache-2.0 | 998 MB | No, browser protocol | Thorondor would write everything Crawl4AI does |
| browserless | 2.67.0, 2026-12-22 [A4] | SSPL-1.0 or commercial | 1,065 MB | Yes, raw HTML | License problem. Smart scraping is a paid feature |
| Steel | 0.5.7-beta, 2026-12-04 [A5] | Apache-2.0 | 1,060 MB | Yes, `/v1/scrape` | Beta. No authentication on its ports |
| Lightpanda | 1.0.10, 2026-12-18 [A6] | AGPL-3.0 | 60 MB | No, browser protocol and MCP | Far lighter: vendor figure 123 MB against 2 GB for 100 pages. Own engine with partial web support. Refuses a user agent that contains `Mozilla` |
| Jina Reader, open source | No releases; last code change 2026-05-22 [A7] | Apache-2.0 | 1,633 MB | Yes | Good output and PDF support. Its HTTP engine imitates Chrome, which contradicts ADR 0202, replaced by [0238](../../../docs/adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md) |
| Scrapling | 0.5.4, 2026-12-13 [A8] | BSD-3-Clause | 666 MB | No, MCP | Main feature is imitation and challenge bypass, against ADR 0202 and [ADR 0206](../../../docs/adr/0206-challenges-and-empty-shells-are-not-content.md) |
| Spider | 2.54.10, 2026-12-13 [A9] | MIT | None found | No, Rust library | Good HTTP-or-browser rules to copy |
| fastCRW | 0.60.1, 2026-12-20 [A10] | AGPL-3.0 | 98 MB | Yes, Firecrawl-compatible | Light, best recall in its own benchmark. First published 2026-03, one vendor. Chrome imitation is on by default and must be disabled |
| Obscura | 0.2.9, 2026-12-10 [A11] | Apache-2.0 | 100 MB | No, browser protocol | Light and blocks private addresses by default. Very young engine |

**Cost of replacing Crawl4AI here.** One client owns the integration, so search, fetch, map and crawl all follow. A replacement means:

- rewriting `orchestrator/clients/crawl4ai_client.py` and its tests (`test_crawl4ai_client.py`, 1,471 lines; `test_upstream_contracts.py`, 225 lines);
- finding another source for links and metadata, which today come from Crawl4AI;
- changing three Compose files and `scripts/check_compose_egress.py`;
- replacing ADRs 0200, 0204, 0207, 0512, 0513, 0518 and 0806.

Complementing it leaves all of that in place and adds one fetch path.

### Is plain HTTP first supported by evidence?

Yes for speed and memory, and yes for success as long as the browser stays as the second step.

| Evidence | Result | Caveat |
|---|---|---|
| Firecrawl scrape-evals, third-party copy, 2025-11 [H1] | Success: Firecrawl cloud 80.9 %, Exa 76.3, Tavily 67.6, Crawl4AI 58.0, Scrapy 54.0, plain requests 50.6, Playwright 39.5 | Vendor-designed; the original repository is no longer available |
| fastCRW benchmark, 2026-05, 1,000 URLs [H2] | Recall: fastCRW 63.7 %, Crawl4AI 60.0, Firecrawl self-hosted 56.0. Median 1.9, 1.9 and 2.3 s | Run by fastCRW |
| The sample | 75 of 93 readable by plain HTTP. Median 0.42 s, 90th percentile 1.26 s | Small, not random |

Four projects already work this way: Crawlee's adaptive crawler [S1], Spider's `smart` mode [S2], Jina Reader [S3] and fastCRW [S4].

**Signals that a page needs a browser**, with where they are used:

| Signal | Used by |
|---|---|
| Very little text after removing scripts and styles (under 200 characters) **and** a framework marker such as `id="root"`, `id="__next"`, `__NUXT__`, `ng-app` | fastCRW |
| Under 1,000 characters of text and 5 or more scripts | fastCRW |
| `noscript` text such as "enable JavaScript" | fastCRW, Spider |
| Hydration identifiers (`__NEXT_DATA__`, `___gatsby`, `data-v-app`) | Spider |
| Token count of the extracted text: retry when nearly empty, accept from 200 tokens | Jina Reader |
| Learned prediction from similar URLs, checked by comparing both results for about 10 % of pages | Crawlee |
| The caller asked for the `javascript` capability | Thorondor's own contract |

**Signals that a browser will not help:** a content type that is not HTML, a robots refusal, `401`, `404`, `410`, `429`, and a recognised challenge.

**Do not use text length alone.** Two of the four short pages in the sample were complete: a forum post and a small discussion thread. Combine it with a script or framework marker.

**What it needs in Thorondor.** [ADR 0200](../../../docs/adr/0200-crawl4ai-fetches-every-page.md) rejected a direct route because no available connector offered connect-time address checks, redirect validation, byte limits, the crawler identity and cancellation together. The first-party egress proxy (`ssrf-proxy/proxy.py`) already resolves once, checks every address and connects to the checked one ([egress proxy](../../../docs/specification/url-safety/egress-proxy.md)). It runs in every stack and nothing uses it. `httpx` through that proxy, with redirects followed one at a time and a streaming byte limit, would cover the list. `plans/retained-proxy-removal/` proposes removing the proxy, so **that plan must wait for this decision**.

### How much blocking comes from what

| Cause | Measured effect | Source |
|---|---|---|
| (a) AI-bot identity, same address | General web: 72.3 % readable with a browser identity, 67.8 % as GPTBot. Publishers: 83.8 % and 54.2 % (July 2026). September: 73.9 and 68.6; 83.1 and 47.2 | [B1] |
| (a) robots.txt | 10.3 % of top sites and 56.4 % of publishers block at least one AI crawler | [B1] |
| (b) Headless browser detection | 15 % of the top 10,000 sites block a headless Chromium that has a normal user agent | [B2] |
| (c) Address reputation | A home connection read 10.7 % (July) and 6.8 % (September) of the sites that blocked a datacenter | [B1] |

The effects overlap and cannot be added. The studies used well-known AI bots; no study was found for an unknown honest bot such as `ThorondorBot`. Cloudflare says machine learning makes most of its bot detections and that its JavaScript check identifies headless browsers [B3]. On the free plan that check is always on [B4]. A plain HTTP request is therefore not always worse than a browser.

### Identity and robots

What the large operators do for fetches that a user asked for:

| Operator | Identity | robots.txt |
|---|---|---|
| OpenAI | `ChatGPT-User` | "robots.txt rules may not apply" [R1] |
| Perplexity | `Perplexity-User` | "generally ignores robots.txt rules" [R2] |
| Google | User-triggered fetchers, `Google-Agent` | "generally ignore robots.txt rules" [R3] |
| Anthropic | `Claude-User` | Its bots honor robots.txt; no exception is stated for `Claude-User` [R4] |

RFC 9309 addresses crawlers that "recursively traverse links" and says its rules "are not a form of access authorization" [R5]. Three options for Thorondor:

| Option | Effect |
|---|---|
| Keep one identity and obey robots everywhere (today) | Simplest and strictest. About 4 % of the sample stays closed |
| Two honest identities: `ThorondorBot` for map and crawl, a user-triggered one such as `Thorondor-User` for a single requested page, both obeying the rules for their own name | Sites can allow one and refuse the other. A `*` rule still closes the page |
| The same two identities, and the user-triggered one does not apply robots.txt | Matches OpenAI, Perplexity and Google. Opens the 4 %, but those sites often refuse anyway. Needs a replacement for ADRs 0202 and 0204 |

In every option, evaluate robots rules in the orchestrator with `orchestrator/robots_policy.py` and send `check_robots_txt: false`. Crawl4AI uses Python's `urllib.robotparser`, which matches part of a name and applies the first matching rule [R6]; RFC 9309 asks for the whole name and the most specific rule. The two gave the same answer for all 91 robots files in the sample, so this is about correctness and a clear outcome, not about more pages.

### Legitimate ways to reach more pages

| Measure | Value here |
|---|---|
| **`Accept: text/markdown`** | 13 of 93 sample pages answered with Markdown. Cloudflare offers it on paid plans [M1]. Costs nothing with plain HTTP. Crawl4AI refuses custom headers in requests [C14] |
| **Site APIs** | Best answer for popular sites that block. GitHub: 60 requests an hour, 5,000 with a token [M2]. Stack Exchange: 10,000 a day [M3]. Wikimedia: 200 a minute with a compliant user agent, 10 without [M4]. arXiv: one request every 3 s, one connection [M5] |
| YouTube transcripts | No official route: caption download needs permission to edit the video [M6] |
| Reddit | Closing: new API requests ended on 2026-10-31 and public access ends in March 2027, according to press coverage [M7] |
| Web Bot Auth | Still an IETF draft [M8]. Each operator needs a key and a public key directory on an own domain [B6]. Cloudflare's verification excludes individuals who run a bot for their own use [B5]. Not useful as a default |
| `llms.txt` | A list of useful pages, not a way in. 8.8 % of sites have one [B1] |

**Paid readers**, as an optional last step that is off by default because the URL goes to a third party:

| Service | Price per 1,000 pages | Free allowance |
|---|---|---|
| Exa contents [P1] | $1 for each content type | See the vendor page |
| Firecrawl cloud [P2] | $0.83 (Standard, annual billing) to $2 (extra credits on the free plan). `401`, `403` and `429` are not charged | 1,000 pages a month |
| Tavily extract [P3] | $1.60 basic, $3.20 advanced. Failures are not charged | 1,000 credits a month, about 5,000 basic pages |
| Jina Reader [P4] | About $0.25 to $0.50, calculated from $0.05 per 1M tokens and 5,000 to 10,000 tokens a page | 10M tokens once |

### Recommendation

In this order; each step is useful without the next.

1. **Fix the client's own rejections:** the size limit, the `captcha` marker, and separate outcomes for robots, block and upstream error.
2. **Upgrade Crawl4AI to 0.9.6 and set a 4 GB memory limit.** Read `success: false` results and map `Access denied by robots.txt` and `Blocked by anti-bot protection`.
3. **Add the plain HTTP path** through the egress proxy, with an honest identity, `Accept: text/markdown`, and the browser signals above. Use it for `robots.txt` and sitemaps too. Upgrade trafilatura from 2.2.0 to 2.4.0, which fixes a crash of `extract()` in concurrent threads and has breaking changes to review [A1].
4. **Decide the identity and robots policy** in a new ADR.
5. **Add site APIs** for GitHub, Stack Exchange, Wikipedia and arXiv, then an optional paid reader.

Not recommended: Firecrawl self-hosted (heavier, AGPL, no better recall), browserless (license), Scrapling and Jina's open-source server (they imitate a browser). Lightpanda is worth a trial later as a light browser step, once step 3 shows how many pages still need one.

### The sample

100 URLs collected by hand, mostly from web search results. Plain `curl` with an invented honest bot name, from a workstation connection and not from the production host, 2026-12-22.

| Result | Pages |
|---|---|
| At least 500 characters of extracted text | 75 (62 HTML, 13 Markdown) |
| Cloudflare challenge (`403`) | 7 |
| Other refusal (`403`) | 4 |
| Short text | 4: YouTube needs JavaScript, Amazon showed an interstitial, 2 were complete short pages |
| Wrong URL (`404`) | 3 |
| Not requested, robots check of the probe | 7 |

Of the 7 not requested, 4 are also closed to `ThorondorBot` under exact-token rules. The other 3 were excluded only for the probe's own name; pages from two of those sites were read later under another neutral name and both returned text. Size and marker figures were computed from the served HTML with a simple cleaner, not from Crawl4AI's output.

## Open questions and unknowns

- **The real failure shares in production.** The current outcomes do not separate the causes. Count them again after steps 1 and 2.
- **How an unknown honest bot is treated** across the web. Only named AI bots have been studied.
- **Whether 4 GB is the right limit.** Page cache and `tmpfs` count towards it. Needs a measurement under load.
- **Whether a site answers differently from the production connection.** The sample used another connection.
- **Memory use of the alternatives.** Only vendor figures were found. Firecrawl publishes no minimum host size [A12].
- **Cloudflare's default for new domains.** Its documentation says all three AI categories are allowed by default [B7]; its announcement says training and agent traffic is blocked on pages with ads from 2026-09-15 [B8].
- **Whether an organization that publishes Thorondor could be verified** for users who host it themselves.
- **Reddit's exact terms.** The official pages could not be read.
- **Uncompressed size of the 0.9.6 image.** Not measured.

## Sources

All verified 2026-12-22.

**Crawl4AI**

- [C1] Tags and digests: https://hub.docker.com/v2/repositories/unclecode/crawl4ai/tags
- [C2] Changelog: https://github.com/unclecode/crawl4ai/blob/v0.9.6/CHANGELOG.md. The `500` in 0.9.2: https://github.com/unclecode/crawl4ai/blob/v0.9.2/deploy/docker/server.py (`crawl`, "check if all of the results are not successful")
- [C3] Advisories: https://github.com/unclecode/crawl4ai/security/advisories
- [C4] https://github.com/unclecode/crawl4ai/blob/v0.9.2/crawl4ai/async_webcrawler.py#L383-L399
- [C5] https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/antibot_detector.py#L138-L188 (unchanged since 0.9.2)
- [C6] https://github.com/unclecode/crawl4ai/blob/v0.9.6/LICENSE
- [C7] https://github.com/unclecode/crawl4ai/issues/2722, https://github.com/unclecode/crawl4ai/issues/2123
- [C8] https://github.com/unclecode/crawl4ai/blob/v0.9.2/deploy/docker/crawler_pool.py, https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/config.yml#L77
- [C9] https://github.com/unclecode/crawl4ai/blob/v0.9.2/deploy/docker/utils.py#L411-L434
- [C10] https://github.com/giampaolo/psutil/blob/master/docs/api.rst
- [C11] https://github.com/openzfs/zfs/issues/10251
- [C12] https://github.com/unclecode/crawl4ai/blob/v0.9.6/docker-compose.yml
- [C13] https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/cgroup-v2.rst
- [C14] https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/async_configs.py (`UNTRUSTED_FORBIDDEN_FIELDS`)

**Alternatives** (image sizes: registry manifests of each project's published image)

- [A1] https://github.com/adbar/trafilatura/releases/tag/v2.4.0
- [A2] https://github.com/firecrawl/firecrawl (`docker-compose.yaml`, `SELF_HOST.md`, `LICENSE`)
- [A3] https://github.com/apify/crawlee-python/releases
- [A4] https://github.com/browserless/browserless (`README.md`, `LICENSE`)
- [A5] https://github.com/steel-dev/steel-browser
- [A6] https://github.com/lightpanda-io/browser
- [A7] https://github.com/jina-ai/reader
- [A8] https://github.com/D4Vinci/Scrapling
- [A9] https://github.com/spider-rs/spider
- [A10] https://github.com/us/crw (`config.default.toml`)
- [A11] https://github.com/h4ckf0r0day/obscura
- [A12] https://docs.firecrawl.dev/contributing/self-host

**HTTP first**

- [H1] https://github.com/martynasoxylabs/scrape-evals (third-party copy of `firecrawl/scrape-evals`, which now returns 404)
- [H2] https://github.com/us/crw/blob/main/BENCHMARKS.md
- [S1] https://github.com/apify/crawlee-python/blob/master/docs/03_concepts/07_playwright_crawler_adaptive.mdx
- [S2] https://github.com/spider-rs/spider/blob/main/spider/src/page.rs (`NO_SCRIPT_JS_REQUIRED`, `HYDRATION_IDS`)
- [S3] https://github.com/jina-ai/reader/blob/main/src/api/crawler.ts
- [S4] https://github.com/us/crw/blob/main/crates/crw-renderer/src/detector.rs (`needs_js_rendering`)

**Blocking**

- [B1] HasData AI Crawler Block Index, vendor study, 10,894 domains: https://hasdata.com/blog/ai-crawler-block-index
- [B2] "Somesite I Used To Crawl", IMC 2025: https://arxiv.org/html/2411.15091v1
- [B3] https://developers.cloudflare.com/bots/concepts/bot-detection-engines/
- [B4] https://developers.cloudflare.com/bots/get-started/bot-fight-mode/
- [B5] https://developers.cloudflare.com/bots/concepts/bot/verified-bots/
- [B6] https://developers.cloudflare.com/bots/reference/bot-verification/web-bot-auth/
- [B7] https://developers.cloudflare.com/bots/additional-configurations/block-ai-bots/
- [B8] https://blog.cloudflare.com/content-independence-day-ai-options/

**Identity, robots and access**

- [R1] https://developers.openai.com/api/docs/bots
- [R2] https://docs.perplexity.ai/guides/bots
- [R3] https://developers.google.com/crawling/docs/crawlers-fetchers/google-user-triggered-fetchers
- [R4] https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler
- [R5] https://www.rfc-editor.org/rfc/rfc9309.html
- [R6] https://github.com/python/cpython/blob/v3.12.12/Lib/urllib/robotparser.py
- [M1] https://developers.cloudflare.com/fundamentals/reference/markdown-for-agents/
- [M2] https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api
- [M3] https://api.stackexchange.com/docs/throttle
- [M4] https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits
- [M5] https://info.arxiv.org/help/api/tou.html
- [M6] https://developers.google.com/youtube/v3/docs/captions/download
- [M7] Press, not official: https://ppc.land/reddit-to-halt-public-data-api-access-in-march-2027-as-14-000-apps-register/
- [M8] https://datatracker.ietf.org/wg/webbotauth/documents/

**Prices**

- [P1] https://exa.ai/pricing
- [P2] https://www.firecrawl.dev/pricing
- [P3] https://docs.tavily.com/documentation/api-credits
- [P4] https://jina.ai/api-dashboard/pricing/, https://jina.ai/reader/
