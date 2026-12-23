# Investigation: search that works

External reference: none.

## Summary

Thorondor is meant to be a private Exa or Tavily: an agent asks a question and gets back cited passages from the live web. In practice almost every search came back empty. The owner's reading was "the engines block us". That is true, but it is one of four causes, and the other three are ours or the home network's:

1. **The search engines recognize our SearXNG as a program on the first request.** The installed version is four months old. A version from today gets answers from the same address, at the same time, for the same question.
2. **Thorondor throws away pages it has already read.** One slow page discards the whole batch, more than four pages at once are refused at once, and ordinary pages count as too large.
3. **The page reader takes too long, because the home router answers at most 20 name lookups a second for the whole house and drops the rest without a word.** Opening several pages at once needs more than that. The time limit then ends the batch, and cause 2 discards it. Repaired on 2026-12-22: the limit is now 500 a second.
4. **The components are four months old.** The old page reader hides why a page failed, and the new one says it.

A throwaway copy with new versions, other settings and a small name-lookup helper, and no change in Thorondor's code, read 27 of 30 pages in five searches and returned 12 or 13 passages for each.

## Destination

An agent on any of the owner's machines asks Thorondor a question and gets relevant, cited passages, day after day, without the owner repairing it. All dependencies are current and stay current.

## Decisions-so-far

- **No paid search service, not even as a backup**: search results come from free sources only. Considered: a paid API as the main source (the research recommendation) or as a backup. Rationale: the owner's words, 2026-12-22: "If we need to resort to paid services I would ditch this project and just paid tavily or exa. This project is to avoid that". This overrides the research recommendation and the first answer given in the same dialog.
- **Searches look like a person's**: the owner's words, 2026-12-22: "It has to be identified just like a human searching". A single page that an agent asked for opens with a normal browser identity and without the `robots.txt` check; site map and site crawl keep the bot name and the robots rules. The single-page rule was stated to the owner as the default on 2026-12-22 and the owner did not object: confirm it with the specification.
- **Reranking and embeddings stay with the hosted provider**: the owner confirmed on 2026-12-22 that this paid provider is acceptable; the exclusion of paid services covers search only. Considered: local models on the server's graphics card. Rationale: ranking is not the problem.
- **SearXNG updates itself about once a week; everything else waits for the owner's approval**: after an update a test search runs, and a failure restores the previous version (owner, 2026-12-22). Considered: approval for every update. Rationale: engines change every few weeks, and the four-month-old version was refused on its first request.
- **The lookup limit of the home router is raised from 20 to 500 a second, and the stack gets no lookup helper** (owner, 2026-12-22; applied and measured the same day). Considered: a helper container that asks the router over TCP. Rationale: the limit slowed every device of the house, and the page test passes without a helper.
- **An interim version serves the agents until the new one is delivered** (owner, 2026-12-22): the deployed code and images of Thorondor, with SearXNG `2026.12.22`, Crawl4AI 0.9.6 and other settings from one extra Compose file. Without that file the old deployment returns.
- **Tests run on the home server, not on the workstation**: the owner gave authority to stop the deployed version and deploy a new one there (2026-12-22).
- **No complete open-source project replaces Thorondor, and no other scraper replaces SearXNG** (research result, confirmed with the specification). Considered: wigolo, DonSeTch, RustXNG, Firecrawl, fastCRW, OpenSERP, degoog and others. Rationale: each one runs SearXNG, scrapes the same engines or calls a hosted API, and none shows months of reliable use from one home address. Ideas worth reimplementing: long rests for an engine that refuses, kept across restarts; dropping an engine's off-topic answer; failover to a hosted provider.
- **Crawl4AI stays and is upgraded** (research result, confirmed with the specification). Considered: Firecrawl, Crawlee, browserless, Scrapling and others. Rationale: no measured gain, and each costs a new client and new isolation work.
- **The specification is approved** (owner, 2026-12-22), with the two recommended answers: `keenable` stays off, because its terms allow personal use only and let it keep queries and addresses, and pages that a search selects open like a requested page, without the robots rules. Considered: `keenable` on the owner's server; robots rules for pages that a search selects.
- **A page with little text is not a failure when it is a text file** (lead, during delivery of ticket 02): Crawl4AI 0.9.6 answers `success: false`, status `200` and `Structural: minimal_text on small page` for `https://httpbin.org/robots.txt` and `https://www.iana.org/robots.txt`, with the text in the answer. Dropping that text reads the rules as empty, so everything would be allowed. Considered: leaving the outcome `upstream_failure` and closing the site, rejected because it closes every site with a short `robots.txt`. HTML pages with little text stay failures.

## Open decisions

- **Ready next**:
  - None that blocks the specification.
- **Fog**: none. The former items are settled in the [specification](spec.md), which the owner approved.

## Exploration & Evidence

Live measurements of 2026-12-22 on the home server, with one public address. The stack had been stopped for six days before the first measurement.

### Recorded calls of real agents, 2026-08-24 to 2026-11-08

| | Calls | Result |
|---|---|---|
| `web_search` | 12 | 1 returned passages; 10 ended `all_crawls_failed` although discovery had found 10 to 42 URLs; 1 ended `search_provider_unavailable` |
| `web_fetch` | 5 | 2 returned content; 2 failed for every URL with `content_too_large` and `capacity_unavailable`; 1 ended `upstream_failure` |

So discovery was degraded in every search, and page reading was what emptied 10 of 12.

### Cause 1: discovery

| Client, same address, same afternoon | Bing | Brave | DuckDuckGo | Mojeek | Qwant | Startpage | Yep | Google | Yahoo |
|---|---|---|---|---|---|---|---|---|---|
| Installed SearXNG `2026.8.22`, first request after six idle days | generic home pages | 429 | CAPTCHA | 0 results | denied | CAPTCHA | HTTP error | not enabled | not enabled |
| Chromium of Crawl4AI 0.9.2, one page load each | no usable page | 429 | relevant results | timeout | no results seen | relevant results | not tried | refused, "unusual traffic" | not tried |
| SearXNG `2026.12.22-3d7dbb6a3`, stock settings | generic, 1 of 10 relevant | 20 results, links unusable (`http:///go/v1/…`) | 10 of 10 relevant | not offered | denied | not offered | HTTP error | 10 results, links unusable | 7 of 7 relevant |

- The refusal comes on the first request after six idle days, so the request rate is not the cause.
- Control: one minute after the new version got ten results from DuckDuckGo, the installed version got a CAPTCHA again.
- Upstream moved to an HTTP client with a browser's TLS fingerprint on 2026-09-04, after the installed version. Details and sources: [SearXNG engines](research/searxng-engines.md).
- Thorondor sends no language (`orchestrator/clients/searxng_client.py`, `_search_params`), which upstream names as a trigger of the DuckDuckGo CAPTCHA and of unrelated Bing results.
- Upstream fixes hold for weeks: DuckDuckGo was reported blocked again on 2026-12-17 and 2026-12-20. The endurance tests below measure this.
- Supported APIs, prices and terms: [Search providers](research/search-providers.md).

#### Endurance

First test, 16:48 to 17:24 UTC, SearXNG `2026.12.22`: one search every five minutes, and three at the same moment every sixth time.

| Engine | Answered | Refusals |
|---|---|---|
| Yahoo | 10 of 10 | none |
| Seznam | 10 of 10 | none |
| Mwmbl | 8 of 10 | 2 timeouts, both in the burst |
| DuckDuckGo | 7 of 10 | CAPTCHA from the third search of the first burst on |
| Brave | 7 of 10 | 429 from the same burst on, 1 timeout |

- Every single search before the burst passed. **So two things get a client refused: how it looks (the installed version) and several searches at once (any version).** One burst was observed.
- At 17:24, while DuckDuckGo refused SearXNG, Chromium on the same address got 14 relevant links from it. One observation; other projects report that challenges reach real browsers later ([Open-source stacks](research/open-source-stacks.md)).
- Yahoo and DuckDuckGo often return the same addresses, so they may not be independent of each other.
- Bing returned 10 of 10 relevant results for one English query with the language `all`, 0 results with `en-GB` and only general recipe pages for a Spanish query with `es-ES`.
- Sources that permit programs answered every single request: Stack Overflow, GitHub, arXiv, Hacker News, Wikipedia, Crossref, Hugging Face and ecosyste.ms.

The second test runs since 17:24 UTC, for up to 48 hours, and behaves like the intended design: one search at a time per engine with 8 to 12 seconds between them, and a rest of 1, 6 and then 24 hours after a refusal. First hour, 16 searches per engine, read at 18:27 UTC:

| Engine | Answered | Refusals |
|---|---|---|
| Yahoo | 15 of 16 | none, 2 timeouts recorded |
| Seznam | 15 of 16 | none, 1 timeout |
| Bing | 15 of 16, only 12 with relevant results | none |
| Mwmbl | 13 of 16, only 7 with five or more relevant results | none, 2 timeouts |
| DuckDuckGo | 0 of 1, then rested | CAPTCHA at 17:24, left over from the first test |

- DuckDuckGo answered again on its first try after one hour of rest: 10 of 10 relevant at 18:25 UTC. One observation: a rest of one hour was enough to end the refusal.
- An engine can answer with unrelated results instead of refusing (Bing), so an answer needs a relevance check before it counts.

### Cause 2: Thorondor discards pages

| Defect | Location | Proof |
|---|---|---|
| The search stage puts a second timeout around the batch, with the same length as the batch deadline of the client. The outer one ends first and marks every page `deadline_cancelled`, finished pages included. This breaks ADR 0201 | `orchestrator/pipeline.py`, `_typed_fetch_outcomes`; `orchestrator/settings.py:226` | Executed with a fake reader: three fast pages and one slow page give 0 usable pages, five times out of five |
| `CRAWL_CONCURRENCY=4` slots and `ADMISSION_WAIT_S=0.05`: pages above the fourth are refused after 50 ms instead of waiting. `research` selects 12 URLs and `deep` 20. Two searches at the same time in one process share the slots | `orchestrator/clients/crawl4ai_client.py`, `_acquire`; ADR 0203 | Executed: 12 fast pages give 4 usable pages. Finding `page-fetch-1` describes the same cause for one host |
| `MAX_CONTENT_BYTES=262144` is compared with Markdown, cleaned HTML and raw HTML added together | `crawl4ai_client.py`, `_content_size`; ADR 0208 | Live: two Wikipedia articles refused as `content_too_large` |
| The request sets no `page_timeout`, so Crawl4AI goes on for 60 s after Thorondor gave up at 15 s | `crawl4ai_client.py`, `_crawl_payload` | Crawl4AI log: `Page.goto: Timeout 60000ms exceeded` |
| Every failure of the installed Crawl4AI is an HTTP `500`, so blocks and robots refusals are reported as a retryable `upstream_failure` | Crawl4AI before 0.9.3 | Live and [Page fetching](research/page-fetching.md) |

### Cause 3: lost name lookups

- With 24 lookups at once over plain UDP, 4 to 5 of 24 get no answer; in other runs up to 14 of 20. It happens on the server and on a second computer, and for all three configured DNS servers. One or two at a time lose none or almost none.
- Over TCP to the same router, and over TLS to two public resolvers, 0 of 24 are lost.
- `ping` loses nothing, so the network itself is sound.
- The router answers for the public DNS servers too: it redirects all plain lookups to its own filter, AdGuard Home.
- **Cause, read from the live settings on 2026-12-22 with the owner's permission:** `ratelimit: 20`, `ratelimit_subnet_len_ipv4: 24` and an empty `ratelimit_whitelist`. These are the defaults of the product: 20 lookups a second, counted for the whole home network together. The router drops the others without an answer, and the client waits for its own timeout.
- Measured at a steady pace: 15 a second gives 75 of 75 answers; 40 a second gives 100 of 200; 80 a second gives 99 of 400, so 20 a second in both cases.
- Two machines at 15 a second each: alone, the server gets 60 of 60; together they get 86 of 120. So a busy Thorondor makes the other devices of the house lose lookups, and they can do the same to it.

- **After the change to 500 a second**, 40 a second gives 200 of 200 answers and 80 a second gives 400 of 400.

The same 16 pages, four at a time, in Crawl4AI 0.9.6:

| Set-up | Readable | Time for all | Slowest readable page |
|---|---|---|---|
| Browser identity, plain lookups | 11 | 43 s | 21.0 s |
| Browser identity, helper that asks the router over TCP | 13 | 7 s | 3.9 s |
| `ThorondorBot` identity, same helper | 12 | 5 s | 1.7 s |
| Plain HTTP, `ThorondorBot`, plain lookups | 10 | 11 s | 6.5 s |
| Browser identity, plain lookups, router limit raised, interim version | 14 | 13 s | 4.6 s |

- One run per row. "Readable" means more than 500 characters after `trafilatura`.
- Identity changed one page (an Akamai site). Cloudflare refused Stack Overflow in every row, and npm in every row except the last.
- GitHub is not blocked: `trafilatura` keeps only 428 characters of a repository page.

### All pieces together

A throwaway stack with the unchanged orchestrator image, SearXNG `2026.12.22` (`duckduckgo`, `yahoo`, `mwmbl`, language `en`), Crawl4AI 0.9.6, the lookup helper, `CRAWL_CONCURRENCY=12`, `CRAWL_PER_HOST_CONCURRENCY=3`, `CRAWL_TIMEOUT_S=25`, `ADMISSION_WAIT_S=10`, `MAX_CONTENT_BYTES=8000000` and `MAX_RESPONSE_BODY_BYTES=16000000`:

| Search | Pages read | Passages | Time |
|---|---|---|---|
| First, alone | 6 of 6 | 12 | 28.7 s |
| Second, alone | 5 of 6 | 12 | 13.0 s |
| Three at the same time | 5 of 6, 5 of 6, 6 of 6 | 13, 13, 13 | 17.4 s, 16.6 s, 36.9 s |

- The installed stack gave 1 of 6 pages and 1 passage for the first question on the same afternoon.
- Most of the time goes to embeddings for chunk boundaries: the hosted embedding provider handled 6 to 8 segments a second, up to 13 s for one page. The rerank call is short.

The interim version, over the route the agents use (MCP over SSH), without the lookup helper and with Seznam added:

| Search | Pages read | Passages | Time |
|---|---|---|---|
| Alone | 6 of 6 | 12 | 25.1 s |
| Three at the same time, one of them in Spanish | 5 of 6, 6 of 6, 5 of 6 | 12, 12, 11 | 12.7 s, 28.8 s, 14.0 s |

- No engine refused in these four searches. One page fetch took 0.8 s.
- The interim version keeps the bot name and the `robots.txt` check of the old deployment, and it does not space out searches.

### Checks made for the specification

On the interim version, 18:54 to 19:20 UTC.

#### Free general sources without a key

Each source was asked three questions, one of them in Spanish, through SearXNG `2026.12.22`. All answered within 3 seconds and none refused. Then the first results of two more questions were read:

| Source | First results | Permission | Use |
|---|---|---|---|
| Keenable | Official pages first for both questions | Search without a key is offered officially: 1,000 requests an hour for each address ([pricing](https://keenable.ai/pricing)). Its [terms](https://keenable.ai/terms) also forbid "robots", so the documents contradict each other | Yes |
| ReaderFunded | Loosely related pages | Yes, with the source named ([API](https://readerfunded.com/api)) | No: too weak |
| Purili | Unrelated pages | Yes, for personal use ([documentation](https://puri.li/developer/documentation)) | No: too weak |

- Keenable is a company with a paid tier above the free one. It can change the free offer, so it is one source among several.
- **An engine name that SearXNG does not have makes it ask every general engine.** `wikipedia` was not loaded, because it needs `general.contact_url`, and the request returned 61 results of the other engines. A client that spaces out engines has to ask only for names that `GET /config` lists.

#### Real browser on result pages

| Page | Result in Chromium of Crawl4AI 0.9.6 |
|---|---|
| DuckDuckGo | 14 links for each of two questions, 8 and 10 of them on topic; three successes in three tries over the day |
| DuckDuckGo without scripts (`html.duckduckgo.com`) | Refused both times, in the same minute |
| Startpage | 15 links twice. Not used: it demands a proof of work that is meant to keep programs out |
| Brave | 6 links, then 429 |

#### Machine-readable addresses of sites that block pages

Read through Crawl4AI: the Stack Exchange API gave the answers of a question in 1.4 s, and the GitHub API and `raw.githubusercontent.com` the README of a repository in 0.7 s and 0.5 s.

#### Larger searches and long pages

| Search | Pages read | Passages | Time |
|---|---|---|---|
| Profile `research` | 12 of 12 | 20 | 26.3 s |
| Profile `deep` | 19 of 20 | 40 | 48.3 s |
| Only Wikipedia articles about the world wars | 2 of 5; the 3 longest were `content_too_large` even at 8,000,000 bytes | 12 | 38.1 s |

- Crawl4AI used at most 1.7 GB of its 3 GB during these searches.
- **One long page took 29.3 s of the 45 s that the chunk stage has**: 347 segments in 6 batches, sent one after another. Past 45 s the whole search fails, so accepting longer pages without a change here would turn slow searches into failed ones.
- **Batches sent at the same time remove that cost**: 512 segments took 3.3 s with four batches at once and 2.6 s with eight, at the same provider and with the same model. For several long pages, 32 batches took 18.4 s with eight at once and 9.9 s with sixteen, and 96 batches took 16.6 s with sixteen. No batch failed.
- The Crawl4AI answers for five Wikipedia articles about the wars had 22.6, 27.1, 5.5, 13.2 and 13.8 MB, because an answer repeats the page in several forms. The cleaned text of the three longest measured had 170,463, 149,104 and 157,651 characters, which is below the 200,000 of the chunking service.

#### Behavior of Crawl4AI 0.9.6 and SearXNG 2026.12.22 that the design depends on

| Fact | Observed |
|---|---|
| `error_message` for `httpbin.org/status/429` | `Blocked by anti-bot protection: HTTP 429 Too Many Requests` |
| The same for a plain `404` and `503` page without text | `Blocked by anti-bot protection: Structural: minimal_text...` and `...: HTTP 503 with near-empty response`, so the text alone does not prove a block |
| A page that never answers (`http://example.com:81/`) | `Page.goto: Timeout 8000ms exceeded` |
| A page that `robots.txt` forbids, with `check_robots_txt` | Status 403, `Access denied by robots.txt` |
| A page opened without a named user agent | Shows itself as Chrome on Linux |
| SearXNG engine `wikipedia` | No result for a question, one for an exact title. The engine `mediawiki` with full-text search gave five results for the question |
| SearXNG `GET /config` | 1 ms. `time_range_support` is true only for `duckduckgo` and `yahoo` among the chosen engines |
| SearXNG `suspended_times`, `ban_time_on_fail` and `max_ban_time_on_fail` at `0` | Accepted. By default SearXNG also suspends an engine after a timeout, and for 7 or 15 days after some CAPTCHAs |

#### Endurance

- The second test ran until 18:35 UTC. It then failed because its SearXNG container was removed by mistake, and it was started again at 18:59 UTC. Its first part, 19 searches for each engine: Yahoo and Seznam 18 answers, Bing 18 (15 on topic), Mwmbl 16 (8 with five or more results on topic), DuckDuckGo 3 of 3 after its rest.
- Results of the engine tests until 2026-12-23 02:43 UTC, with one request for an engine every five minutes and a burst of three every half hour. Yahoo answered 157 of 161 requests and Seznam 157 of 161, all with five or more results on topic; the others were time-outs of the network. DuckDuckGo answered 59 of 67 and asked for a CAPTCHA 6 times, each followed by its rest. Mwmbl answered 143 of 161 (83 on topic), Bing 129 of 161 (106 on topic). The test of the services without a key, 122 requests each: Keenable 121 answers, Purili 122 (116 on topic), ReaderFunded 101 (99 on topic, 21 time-outs).
- Bing left the default engines during the delivery. In the live check of ticket 05 all five questions put to it got results for one word of the question only, such as dictionary pages for "difference between zfs snapshot and clone", and two direct requests with the language `all` did the same. The weak off-topic rule accepts such an answer. Upstream knows the behavior and has no dependable remedy ([#4964](https://github.com/searxng/searxng/issues/4964), [#6671](https://github.com/searxng/searxng/pull/6671), [#6944](https://github.com/searxng/searxng/issues/6944)). `bing` stays in the settings of SearXNG, so `DISCOVERY_ENGINES` can bring it back.
- The second test was continued at 21:53 UTC on 2026-12-22 by a version that also stores the results, at the same pace and until the same end. Every second request to Bing carries a country, to test the remedy of #6944. The first nine requests to Bing: none was on topic. Four without a country gave pages about one word, such as the dictionary entry `mejor` for "mejor epoca para viajar a japon"; of five with `en-GB`, three were empty and two gave start pages.
- A stricter off-topic rule, two words of the question instead of one, was tried on the same stored answers and rejected: it accepts two of the six answers of Bing, and drops an answer of Mwmbl that is on topic.

- The analysis of the finished branch on the organization's SonarQube server reported 402 issues: 87 new ones, and 315 older ones that only its newer rule profile reports. The owner decided on 2026-12-23 to fix them all and to leave the copied documentation checker out of the analysis, and allowed up to 20 more live searches to check the final version.
- The first independent live check failed on 2026-12-22. The browser of Crawl4AI kept a process for each idle service worker and reached its process limit after 18 searches ([0240](../../docs/adr/0240-a-browser-session-ends-after-25-pages.md)), and one `503` of the embedding provider degraded an answer ([0424](../../docs/adr/0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)). Both are fixed. Two of its 20 searches asked only Mwmbl, because all engines were in their pause. The owner decided on 2026-12-23 that a search then waits for an engine, up to 14 seconds.
- The second independent live check passed for US-01 to US-13 on 2026-12-23, with 10 of 10 good answers, a median of 9.0 seconds and a longest of 13.7. It found two older defects outside the contract: pages were read from a shortened copy ([0242](../../docs/adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)), and a site map followed about six links of each page. A trial of the full browser on that day was refused by three of 48 sites that accept the reduced one ([0241](../../docs/adr/0241-pages-are-opened-with-the-reduced-browser.md)).
- The third live check, without searches, confirmed both corrections and found four more defects: the extractor forgot paragraphs of a page it had read three times, took one chapter of RFC 9110 for all of it, and read the notices for browsers without scripts, and a sitemap with addresses out of scope used up the discovery limit. A comparison on 222 saved pages also showed that only 1,470 of 2,766 code blocks arrived with every line intact. All are corrected ([0146](../../docs/adr/0146-a-page-is-simplified-before-its-text-is-extracted.md), [0315](../../docs/adr/0315-discovery-combines-sitemaps-and-links.md)).
- The fourth live check, without searches, confirmed those corrections and failed on code: of 3,338 blocks on 84 documentation pages, 78% had the lines that a browser shows, 133 fences stood behind text, `laravel.com` lost all its blocks, and two corrections had broken lines on `vite.dev` and `shiki.style`. The code is now taken out before the extraction and written back afterwards ([0146](../../docs/adr/0146-a-page-is-simplified-before-its-text-is-extracted.md)): 3,317 of the 3,338 blocks are right, no page of either collection got worse, and 2,717 of 2,765 blocks are right on the 222 saved pages. The check also found that a crawl of a part of `kubernetes.io` spent its whole time on sitemaps, which now may use a third of it ([0315](../../docs/adr/0315-discovery-combines-sitemaps-and-links.md)). A look at real pages after these corrections showed that 4 of 110 sites add most of their text just after loading, so a requested page is now read one second later ([0242](../../docs/adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)).
- The fifth live check, without searches, confirmed all corrections of the fourth, with 99.6% of the code blocks right, and failed on one new defect: 98 programs on `geeksforgeeks.org` and `kotlinlang.org` arrived on one line, because the rule for code inside a sentence also took programs in a `code` element. The rule now looks at where the element stands. The comparison of 399 saved pages for this correction also showed that trafilatura loses or moves the marked words inside such code on reference pages, which is corrected as well ([0146](../../docs/adr/0146-a-page-is-simplified-before-its-text-is-extracted.md)).
- The sixth live check, without searches, passed on 2026-12-23: 3,323 of 3,338 code blocks right on the 84 documentation pages, no text with code worse on 464 pages, and every earlier correction confirmed. It left small findings: inline code whose source is wrapped becomes a block when it stands in a list item (4 places on 464 pages), and a page that fills itself later than one second after loading, such as the Swift language guide, arrives without its text.
- The owner decided on 2026-12-23 that no Codex review takes place. Gate 3 is therefore skipped on the owner's instruction, and the Proof Bundle and the pull request say so.

### Versions

| Component | Installed | Newest on 2026-12-22 |
|---|---|---|
| SearXNG | `2026.8.22-9fea41204` | `2026.12.22-3d7dbb6a3` (rolling, several a day) |
| Crawl4AI | 0.9.2 | 0.9.6 |
| Python base image | `python@sha256:7e3a6aca…` (3.13 slim) | `3.13-slim@sha256:608ead88…`; `3.14-slim` exists |
| `fastapi` | 0.141.1 | 0.168.4 |
| `uvicorn` | 0.52.4 | 0.58.0 |
| `httpx` | 0.28.1 | 0.29.0 |
| `pydantic` | 2.13.4 | 2.14.4 |
| `mcp` | 2.1.0 | 2.4.0 |
| `trafilatura` | 2.2.0 | 2.4.0 |
| `numpy` | 2.5.2 | 2.5.5 |
| `idna` | 3.19 | 3.22 |
| `ruff`, `pytest`, `coverage`, `anyio` | 0.16.4, 9.1.1, 7.15.4, 4.14.2 | 0.17.8, 9.2.0, 7.18.0, 4.16.0 |
| `textual`, `rich`, `respx` | 8.2.8, 15.0.0, 0.23.1 | same |
| Text Embeddings Inference | digest `af92a385…` | 1.10.1 |
| llama.cpp server | digest `2244d2b2…` | 1.2.0 |

44 of 61 transitive Python packages are behind as well. Crawl4AI 0.9.3 to 0.9.6 fix 25 published advisories.

### Research notes

- [Search providers](research/search-providers.md)
- [SearXNG engines](research/searxng-engines.md)
- [Page fetching](research/page-fetching.md)
- [Open-source stacks](research/open-source-stacks.md)

## Out of scope

- Solving CAPTCHAs, proxy pools and other ways to defeat an access control: they need constant repair and put the home address at risk.
- Local model serving on the server's graphics card: reranking stays as it is.
