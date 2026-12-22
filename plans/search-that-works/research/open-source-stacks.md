# Research: open-source projects that give agents self-hosted web search

- **Date:** 2026-12-22
- **Question:** Which open-source projects, active in the second half of 2026, could replace Thorondor's discovery stage, its page reading, or all of it? Where do their search results really come from, and is any of them credibly not blocked from a home connection?

Related notes: [SearXNG engines](searxng-engines.md), [search providers](search-providers.md), [page fetching](page-fetching.md).

## Key findings

1. **Verdict: adopt no project whole, and do not replace SearXNG with another scraper.** Almost every "self-hosted" project gets its results in one of three ways: it runs SearXNG, it scrapes the same public engines itself, or it calls a hosted API. The first two meet the same refusals Thorondor meets. Changing the front end does not change who answers.
2. **No project has credible evidence of working for months from one home address without a hosted API.** The most carefully measured one, wigolo, published its own failures: in its latest residential test, five runs of 20 queries in just over an hour, every run was challenged and the on-topic answers were 17, 17, 15, 7 and 6 of 20 [W1]. The last two runs sent the queries in another order.
3. **The refusals measured on the Thorondor server are normal.** wigolo tested candidates on 2026-12-02 from a developer machine: Brave 429, Mojeek CAPTCHA, Qwant 403, Yep 403, Ecosia 403, Yandex CAPTCHA [W2]. RustXNG found the same on the first request on 2026-11-04 and turned those engines off [R1].
4. **"Identify as a human" is only partly solvable.** A coherent browser identity and a kept session help: together with a changed query address, they took wigolo's Bing answers from 9 to 20 on-topic out of 20 on one machine [W3]. They do not last: later challenges also reached real browsers on the same address, "rate limits on the address, not on the request shape" [W4]. Whoogle, 11,500 stars, shut down on 2026-07-24 because Google closed its access [WH].
5. **The projects that need reliability use hosted search.** Of the ten agent tools checked, none has SearXNG as its default. OpenCode ships six search providers, all hosted. OpenClaw tries SearXNG last. Firecrawl's own local program sends search to its cloud because "there is no search index on your machine" [F1]. DonSeTch, a "keyless local" tool, now also queries the hosted endpoints of Parallel, Keenable and Exa by default [D1].
6. **What to take from others:** (a) a hosted API as the main source, with failover; (b) an engine health record that survives restarts, with long rests; (c) a check that drops off-topic answers, because Bing refuses by answering HTTP 200 with unrelated pages; (d) optionally, a local index of the documentation sites the agents use most.

## Where the results come from

Classes: **(a)** scrapes public engines over HTTP, **(b)** drives a browser on engine pages, **(c)** runs or needs SearXNG, **(d)** hosted API, **(e)** its own index. Stars show attention, not reliability. "90 d" is the number of commits since 2026-09-22.

### Projects that could cover a whole stage

| Project | License, activity | Where results come from | Evidence on blocking | Could replace |
|---|---|---|---|---|
| [wigolo][wigolo] | AGPL-3.0 or commercial; v0.4.0 2026-12-14; 1,074 commits in 90 d, nearly all by one person; 5.7k stars; "public beta" | **(a)** Bing and DuckDuckGo, plus Wikipedia; **(b)** Bing in the installed Edge or Chrome as last resort; **(d)** Brave with a key [W5] | Own measurements: unreliable (findings 2 to 4) | All stages on paper: search, fetch, crawl, map, MCP, REST, exact citations |
| [DonSeTch][donsetch] | AGPL-3.0; v5.7.17 2026-12-22; created 2026-08; one main author; 1.4k stars | **(a)** Bing, DuckDuckGo, Yahoo, Brave, Yandex, Google [D2]; **(d)** hosted keyless Exa, Parallel, Keenable, on by default [D1] | README: "every local engine can end up rate-limited or in cooldown at once" [D3]. One user: all engines failed on two addresses and on a residential proxy [D4] | Search, fetch, crawl. MCP and command line |
| [RustXNG][rustxng] | AGPL-3.0; v1.2.0 2026-12-20; created 2026-10; 366 commits in 90 d, one author; 1.6k stars | Default: 35 keyless sources with a documented API or feed, and **(e)** local indexes. DuckDuckGo, Brave, Mojeek and Bing are off [R2] | Does not try to pass blocks. General web coverage is weak without a paid API (see below) | SearXNG: it declares the same JSON shape [R3]. Also scrape, map, crawl, MCP |
| [Firecrawl][firecrawl] self-hosted | AGPL-3.0; v2.11.0 2026-06-19; 807 commits in 90 d; company | **(c)** SearXNG if configured, otherwise **(a)** DuckDuckGo [F2] | Open report: empty results reported as success for days at low volume, with Google 429 in the log. That server is behind a corporate proxy and its version is unconfirmed, so it is weak evidence for a home line [F3] | Fetch, map, crawl. Not search |
| [Firecrawl Local][fclocal] | AGPL-3.0, one binary | **(d)** Firecrawl Cloud, no key, rate limited [F1] | Not applicable | Fetch, map, crawl |
| [fastCRW][crw] | AGPL-3.0; v0.60.1 2026-12-20; 598 commits in 90 d; 1.4k stars | **(c)** starts an unmodified SearXNG [C1] | Same as SearXNG. Its published answer benchmark is for the product, whose cloud adds managed proxies | Fetch, map, crawl. Not search |
| [GroktoCrawl][grokto] | MIT; v1.2.3 2026-12-21; one author; 90 stars | **(d)** Brave API, through its own metasearch [SlopSearX][slop], which also scrapes Google and DuckDuckGo [G1] | Without a Brave key "every single one returns zero results" [G2]. The author refuses to add bypasses and recommends the Brave key [G3] | Firecrawl-compatible API, crawl jobs, MCP, reports with citations. Runs more than ten services |
| [OpenSERP][openserp] | MIT; v0.8.22 2026-11-25; 21 commits in 90 d; 1.7k stars | **(b)** Google, Bing, Yandex, Baidu, DuckDuckGo, Ecosia in Chromium | README: "Browser mode does not eliminate these" [O1]. Google CAPTCHA on the first request from a residential network, open since July [O2]. Its paid CAPTCHA solver is off by default | Discovery; basic extraction |
| [forage][forage] | AGPL-3.0; v1.4.3 2026-12-19; created 2026-08; one author; 89 stars | **(b)** Google, Bing, DuckDuckGo, one at a time, in a visible (headed) browser, at least 2.5 s apart [FO1]; **(c)** optional | No measurements. Notes that headless Chromium gets an anti-bot page from Google at once | Discovery: it answers SearXNG's API but ignores `time_range` [FO2]. Extraction |
| [degoog][degoog] | AGPL-3.0; 1.3.0 2026-12-12; 340 commits in 90 d, several maintainers; 2.7k stars | **(a)** plugins per engine; **(b)** optional real Firefox (see below) | Brave 429 fixed in October, broken again in November [DE1] | Discovery only |

### Projects that only wrap another source

| Project | Source of results |
|---|---|
| [Vane][vane] (was Perplexica) | (c) SearXNG only [V1]. Last release 2026-04-10, 2 commits in 90 d |
| [Local Deep Research][ldr] | (c) SearXNG by default [L1]; many optional APIs; MIT |
| [GPT Researcher][gptr], [Morphic][morphic] | (d) Tavily by default [GR1] [MO1] |
| [SearCrawl][searcrawl], [searxNcrawl][searxncrawl], [searxng-mcp][tadmstr], [AgentSearch][agentsearch] | (c) SearXNG [S1] [S2] [S3] [S4]. The first two are SearXNG plus Crawl4AI, which is Thorondor without the evidence layer. AgentSearch adds a browser fallback on DuckDuckGo and Bing and does not solve challenges |
| [Kindly][kindly] | (d) Serper, Tavily and others, or (c) SearXNG [K1]. No keyless source |
| [search2ai][search2ai] | (d) a gateway over about 20 hosted providers, with failover; MIT |
| [Agent-Reach][reach] | (d) Exa's hosted endpoint for web search [A1] |
| [ddgs][ddgs], [mcpsurfr][mcpsurfr] | (a) `ddgs` scrapes DuckDuckGo, Brave, Startpage, Mojeek and Yahoo with a random browser identity [DD1]. Bing, Google and Yandex are disabled in the code. One report shows every engine empty [DD2] |
| [open-webSearch][ows] | (a) Bing China, DuckDuckGo, Brave, Startpage and others; it also calls Exa's private website endpoint [OW1] |
| [websurfx][websurfx], [svipall][svipall] | (a) the same engines |
| [Crawl4AI][crawl4ai], browser-use, agent-browser | None. They read pages or drive a browser. Crawl4AI's search exists only in its paid cloud |

### Projects with their own index

Whether an open index can be a main source is covered in [search providers](search-providers.md). In short: Stract is archived; Mwmbl allows 1,000 anonymous requests a month [M1] and was on topic for 16 of 20 developer queries [W2]; Marginalia needs its own key for real use [M2]; Open Web Index offers downloads under a research license and had no search API in April 2026 [OWI]. YaCy is active, but its result quality was not checked.

## The "real browser, like a person" approach

This is what the owner asked about, so it was checked separately.

| Project | How it works | Evidence |
|---|---|---|
| [gsearch][gsearch] (MIT, one author, created 2026-10-18, 12 stars) | Google in a modified Firefox with a saved identity and cookies. Limits itself to 20 searches an hour and 150 a day [GS1], and rests until midnight after a CAPTCHA | The author claims 29 of 29 searches served at home, over six test runs. The latest write-up is five searches in one session and says "one session is an anecdote" [GS2]. Automated Chrome was refused 2 of 2 times on the same line, headless and headed [GS3] |
| [google-surf-mcp][surf] (MIT, 305 stars) | Google in the installed Chrome with its own logged-out profile. When a CAPTCHA appears, it opens a window for the user | A user on a daily-use machine: CAPTCHA on first use, and again "like after 1 hour" [SU1]. He still calls it "a bit annoying but usable" |
| [degoog][degoog] with the 4play extension | A Firefox on a real desktop lends its session to the server | The documentation calls it "the strongest option" [DE3]. It needs a display, "Headless or software-rendered Firefox doesn't work well yet", and it "Leaves tabs open when a CAPTCHA needs you" [DE2]. No measurements |
| wigolo's last resort | The installed Edge or Chrome, headless, on Bing | Live results "remain unverified" in the change that added it [W6] |

What this means:

- It can work at low volume, and no source shows that it lasts. The longest dated record found covers less than three weeks (2026-10-16 to 2026-11-02), from one author, in short sessions.
- It needs a person nearby to solve challenges, which a server used by unattended agents does not have.
- Projects that solve CAPTCHAs by program or depend on proxies were not considered further. `noapi-google-search-mcp` is an example of the first [X1], `google-browser-scraper` of the second [X2].

### What the engines say about automated queries

| Engine | Rule |
|---|---|
| Google | The terms forbid "using automated means to access content … in violation of the machine-readable instructions"; `robots.txt` has `Disallow: /search` for every client [T1] [T2] |
| Startpage | The terms forbid "any robot, spider, search/retrieval application, or other automated device" [T3] |
| Mojeek | The terms forbid automated access except for API customers, and scraping without consent [T4] |
| Bing | The terms allow Bing content for "noncommercial, personal use only" and forbid "impermissible scraping" [T5]; `robots.txt` has `Disallow: /search` for every client [T9] |
| DuckDuckGo | The use policy does not mention automated queries; `robots.txt` disallows `/html` and `/lite` on the main host, while the hosts `html.` and `lite.` allow all paths [T6] [T7] |
| Brave | `robots.txt` disallows `/search` [T8]. The terms of the search page were not found |
| Qwant, Yep | Not verified |

RustXNG reviewed the same terms and concluded that private or personal use does not lift them [R4].

## What agent tools ship

| Tool | Search it ships | Default |
|---|---|---|
| OpenCode | Exa, Firecrawl, Parallel, Perplexity, Tavily, TinyFish, or the user's Claude plan [H1] | Asks at the first search. "Random" fails over between them |
| Hermes Agent | Firecrawl, Parallel, Tavily, Perplexity, Exa, SearXNG, Brave, `ddgs`, tried in that order [H2] | Documented default is Firecrawl. Without any key it rotates over the free tiers of Exa, Parallel, Firecrawl and Keenable |
| OpenClaw | 17 providers | The model's own search, then Brave first and SearXNG last of 12 [H3]. For DuckDuckGo it says: "For production, use Brave Search or another provider with an API" [H4] |
| Codex | OpenAI's hosted search | "Cached" mode [H5] |
| Gemini CLI | Google Search through the Gemini API [H6] | The same |
| Cline | The search built into the connected model provider; the example plugin uses Exa [H7] | The same |
| Goose | A built-in skill | Tavily if there is a key, then SearXNG, then `ddgs` [H8] |
| Open WebUI | About 30 adapters, including SearXNG and OpenSERP | Off, with no engine chosen [H9] |
| LibreChat | Serper, SearXNG, Tavily, Keenable | None. Its example file warns: "DuckDuckGo serves CAPTCHAs to most self-hosted instances" [H10] |
| Pi | No web search among its built-in tools [H11] | None |

OpenHands has a search key setting whose example is a Tavily key; the backend that uses it was not read.

## Constraints, options, and trade-offs

### Options

| Option | Gain | Cost and risk |
|---|---|---|
| **A. Keep Thorondor; make a hosted API the main source; keep SearXNG as the adapter and for keyless specialist sources** (recommended) | Fixes the measured cause. No engine code: see [search providers](search-providers.md) | $0 to $5 a month up to 10,000 searches with the provider recommended there. Queries reach that company. Failover needs a small change |
| B. Only upgrade SearXNG | One line changed. Restores some engines, because the pinned image predates the browser-like client | Fixes hold for weeks: see [SearXNG engines](searxng-engines.md). Do it together with A |
| C. Replace SearXNG with RustXNG | Documented source policy, long rests, local index, one binary | Two months old, one author, main documents in Japanese. The large engines are off, so it needs a hosted API as well |
| D. Replace SearXNG with OpenSERP, forage or degoog | Real browser on engine pages | Same refusals. More memory. Breaks the terms of at least Google |
| E. Replace Thorondor with wigolo | The closest set of features | Rewrites every contract, loses the tested evidence layer, AGPL-3.0, changes daily, and its keyless search is the part that fails |
| F. Replace page reading with Firecrawl Local or fastCRW | One small binary instead of Crawl4AI | A new client and new isolation work for no proven gain: see [page fetching](page-fetching.md) |

### Features compared with Thorondor

| Feature | Thorondor | wigolo | RustXNG | GroktoCrawl | Firecrawl |
|---|---|---|---|---|---|
| Passages with citations | Yes, checked against the text | Yes, exact positions | Quotes in `research` | In generated answers | Not checked |
| Reranking | Hosted model | Local model, optional | Not checked | Optional hosted service | Not checked |
| Typed fetch outcomes | 17 codes | Labeled failures, such as `blocked_by_challenge` | Status per page | Challenge pages detected | Open reports of block pages returned as success [F5] |
| Map and crawl | Yes, durable jobs | Yes | Yes | Yes, durable records | Yes |
| MCP and REST | Both | Both | Both | Both | Both |
| License | MIT | AGPL-3.0 | AGPL-3.0 | MIT | AGPL-3.0 |

Resources: wigolo's first search peaked at 1.6 GB plus 0.7 GB for child processes [W7]. Firecrawl's Compose file runs an API with workers, Playwright, Redis, RabbitMQ, PostgreSQL and FoundationDB [F4].

**License.** An AGPL-3.0 program can run unmodified next to Thorondor, as SearXNG does today ([ADR 0100](../../../docs/adr/0100-searxng-runs-unmodified.md)). Its code must not be copied into this MIT repository. Ideas can be reimplemented. (*Reading of the licenses, not legal advice.*)

### What to learn, with the source to read

1. **Do not keep asking an engine that refuses.** RustXNG rests a refusing engine for 1 hour, then 6 hours, 24 hours and 7 days, and resets after a success [R5]. wigolo keeps the rest on disk, so a restart does not forget it, never retries a challenge, and spaces requests to one engine by at least 250 ms plus random time [W8] [W9]. wigolo measured shorter rests and found no gain [W1].
2. **Treat an off-topic answer as a failure.** wigolo drops an engine's whole answer unless at least two of the first three results carry the main words of the query [W10]. SearXNG does not report this case, so Thorondor would have to check it.
3. **Report the state of the search.** wigolo returns `ok`, `partial`, `empty` or `failed`.
4. **Fail over between hosted providers with a rest.** OpenCode waits for `Retry-After`, or 60 seconds, after a rate limit and 15 minutes after a used-up quota [H1].
5. **Know what permitted keyless sources cost in quality.** RustXNG's own test on 100 documentation questions:

   | RustXNG configuration | Right page in the first five |
   |---|---|
   | Permitted keyless sources and its local index | 67 and 69 of 100 |
   | The same day, before the restricted sources were removed | 84 of 100 |
   | An experimental permitted set plus the paid Exa API | 92 of 100 |
   | Exa alone, measured at another time | 91 of 100 |

   These are the author's numbers, on questions that also guided the tuning, and the local index holds some of the answer sites [R6]. The direction agrees with the other evidence: a hosted general index does most of the work, and keyless permitted sources add little to it.
6. **A local index of chosen documentation sites** answers without any engine. It fits a few coding agents, but it is new work and contradicts [ADR 0132](../../../docs/adr/0132-search-keeps-no-index.md).

### Migration cost of the discovery stage

Low for option A. Thorondor reaches SearXNG through one client of 190 lines, `orchestrator/clients/searxng_client.py`, and [ADR 0144](../../../docs/adr/0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md) keeps every engine behind it, except DuckDuckGo in the browser. RustXNG and forage claim to answer the same request, so option C could be tried by changing `SEARXNG_URL`. Neither was run.

## Open questions and unknowns

- **Nothing was installed or run.** Every reliability statement comes from the projects' own reports and issues.
- **No long-term data exists** for any project from a home address. A project may work well and not publish it. A trial of gsearch or forage at a few searches an hour would be the only way to know, and it would break Google's terms.
- wigolo's two residential tests disagree: 0 challenges in 27 queries on 2026-12-02 and challenges in every run two days later. Whether the earlier traffic caused the later refusals is unknown.
- The limits of the keyless hosted endpoints that Hermes Agent and DonSeTch use (Exa, Parallel, Firecrawl, Keenable), and whether their terms allow this use, belong to [search providers](search-providers.md).
- Community discussions on Reddit could not be read through search. The evidence is from GitHub issues.
- Not examined in the source: 4get, YaCy, and small MCP servers with few users. The terms of Qwant, Yep and Brave Search were not verified.
- fastCRW's and google-surf-mcp's benchmark results are claims of their authors.

## Sources

All links verified 2026-12-22. Repository links are pinned to the commit read.

**wigolo**
- [W1] Residential and datacenter runs, 2026-12-04: https://github.com/KnockOutEZ/wigolo/pull/910
- [W2] Engine candidates, 2026-12-02: https://github.com/KnockOutEZ/wigolo/issues/800#issuecomment-7338217419
- [W3] Bing request shapes, 2026-11-30: https://github.com/KnockOutEZ/wigolo/issues/738#issuecomment-7277957683
- [W4] DuckDuckGo measurements, 2026-12-02: https://github.com/KnockOutEZ/wigolo/issues/796
- [W5] General engines: [`src/search/core/verticals/general.ts:L41-L73`](https://github.com/KnockOutEZ/wigolo/blob/044c60a68c92f0d73ab165881ad9d303416bb9d3/src/search/core/verticals/general.ts#L41-L73)
- [W6] Browser lane: https://github.com/KnockOutEZ/wigolo/pull/873
- [W7] Memory: [`docs/measurements.md:L270-L284`](https://github.com/KnockOutEZ/wigolo/blob/044c60a68c92f0d73ab165881ad9d303416bb9d3/docs/measurements.md?plain=1#L270-L284)
- [W8] Health record: [`src/search/core/engine-ledger.ts:L1-L68`](https://github.com/KnockOutEZ/wigolo/blob/044c60a68c92f0d73ab165881ad9d303416bb9d3/src/search/core/engine-ledger.ts#L1-L68)
- [W9] Pacing: [`src/search/core/engine-base.ts:L197-L201`](https://github.com/KnockOutEZ/wigolo/blob/044c60a68c92f0d73ab165881ad9d303416bb9d3/src/search/core/engine-base.ts#L197-L201)
- [W10] Off-topic check: [`docs/measurements.md:L48-L55`](https://github.com/KnockOutEZ/wigolo/blob/044c60a68c92f0d73ab165881ad9d303416bb9d3/docs/measurements.md?plain=1#L48-L55)

**DonSeTch**
- [D1] Hosted keyless sources on by default: [`src/config.rs:L150-L158`](https://github.com/dondai44423/donsetch/blob/1f3b342caed5241187a3c06c901c6973f618e035/src/config.rs#L150-L158)
- [D2] Engine addresses: [`src/search/engines.rs:L614-L635`](https://github.com/dondai44423/donsetch/blob/1f3b342caed5241187a3c06c901c6973f618e035/src/search/engines.rs#L614-L635)
- [D3] Limits: [`README.md:L205`](https://github.com/dondai44423/donsetch/blob/1f3b342caed5241187a3c06c901c6973f618e035/README.md?plain=1#L205)
- [D4] All engines failing: https://github.com/dondai44423/donsetch/issues/449

**RustXNG**
- [R1] Engines refused on the first request: [`docs/PROVIDERS.md:L103`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/docs/PROVIDERS.md?plain=1#L103)
- [R2] Profiles: [`README.md:L226-L234`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/README.md?plain=1#L226-L234) and [`settings.toml:L269-L294`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/settings.toml#L269-L294)
- [R3] JSON compatibility: [`docs/COMPATIBILITY.md:L13`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/docs/COMPATIBILITY.md?plain=1#L13)
- [R4] Terms and private use: [`settings.full.toml:L7-L16`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/settings.full.toml#L7-L16)
- [R5] Rest periods: [`src/engine/state.rs:L14-L18`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/src/engine/state.rs#L14-L18)
- [R6] Measurements, 2026-11-05: [`docs/ISSUE-RESOLUTION-2026-11-05.md:L15-L27`](https://github.com/RustXNG/RustXNG/blob/d4031fca4bfacb846b942ef54f5a28548fe19e4d/docs/ISSUE-RESOLUTION-2026-11-05.md?plain=1#L15-L27)

**Firecrawl, fastCRW, GroktoCrawl, SlopSearX**
- [F1] What Firecrawl Local sends to the cloud: [`apps/local/README.md:L158-L166`](https://github.com/firecrawl/firecrawl/blob/25528c1c5e872a67638ddabebeffc331f6d77db2/apps/local/README.md?plain=1#L158-L166)
- [F2] Search providers: [`apps/api/src/service/search-providers.ts:L35-L41`](https://github.com/firecrawl/firecrawl/blob/25528c1c5e872a67638ddabebeffc331f6d77db2/apps/api/src/service/search-providers.ts#L35-L41) and [`apps/api/src/search/providers.ts:L28-L88`](https://github.com/firecrawl/firecrawl/blob/25528c1c5e872a67638ddabebeffc331f6d77db2/apps/api/src/search/providers.ts#L28-L88)
- [F3] Empty self-hosted search: https://github.com/firecrawl/firecrawl/issues/5472
- [F4] Services: [`SELF_HOST.md:L44-L48`](https://github.com/firecrawl/firecrawl/blob/25528c1c5e872a67638ddabebeffc331f6d77db2/SELF_HOST.md?plain=1#L44-L48)
- [F5] Block pages as success: https://github.com/firecrawl/firecrawl/issues/5963 and https://github.com/firecrawl/firecrawl/issues/5856
- [C1] fastCRW: [`docker-compose.yml:L88-L89`](https://github.com/fastcrw/crw/blob/2095c6d1ac8e579d86c895d261a4b43b203cc674/docker-compose.yml#L88-L89) and [`config.default.toml:L245-L251`](https://github.com/fastcrw/crw/blob/2095c6d1ac8e579d86c895d261a4b43b203cc674/config.default.toml#L245-L251)
- [G1] GroktoCrawl and its search service: [`docker-compose.yml:L71-L80`](https://github.com/groktopus/groktocrawl/blob/9bf72d44df9448c2341dbfa7a1219abf6980a7ad/docker-compose.yml#L71-L80)
- [G2] Empty without a key: https://github.com/groktopus/groktocrawl/issues/406
- [G3] SlopSearX on scraping: [`README.md:L329-L335`](https://github.com/Magnus919/SlopSearX/blob/900900a4ff5f662fef9c8589af9defff12cea8df/README.md?plain=1#L329-L335) and https://github.com/Magnus919/SlopSearX/issues/426

**Browser-based search**
- [O1] OpenSERP: [`README.md:L369`](https://github.com/karust/openserp/blob/0f9eefd2691b47e5e77a8251aa8256b36ce869b2/README.md?plain=1#L369)
- [O2] CAPTCHA on the first request: https://github.com/karust/openserp/issues/36
- [FO1] forage: [`config.example.yaml:L38-L53`](https://github.com/aldemaroc/forage/blob/bddfb76f27c10f2c21a4507daa6c9d0bec7d7447/config.example.yaml#L38-L53) and [`config.example.yaml:L240-L257`](https://github.com/aldemaroc/forage/blob/bddfb76f27c10f2c21a4507daa6c9d0bec7d7447/config.example.yaml#L240-L257)
- [FO2] forage as SearXNG: [`docs/api/searxng.md:L10-L37`](https://github.com/aldemaroc/forage/blob/bddfb76f27c10f2c21a4507daa6c9d0bec7d7447/docs/api/searxng.md?plain=1#L10-L37)
- [DE1] degoog, Brave: https://github.com/degoog-org/degoog/issues/330 and https://github.com/degoog-org/degoog/issues/422
- [DE2] 4play transport: [`transports/lolcat-4play/README.md:L10-L37`](https://github.com/degoog-org/official-extensions/blob/2a3321f3db1bfef971dd6e41b797e3ecc675912b/transports/lolcat-4play/README.md?plain=1#L10-L37)
- [DE3] Transports: https://degoog-org.github.io/docs/tips-and-tricks.html
- [GS1] gsearch limits: [`packages/gsearch-core/src/gsearch_core/pacing.py:L14-L16`](https://github.com/RayenMlayeh/gsearch/blob/439b6ccc303a574e821e75b4c796383312678d3f/packages/gsearch-core/src/gsearch_core/pacing.py#L14-L16)
- [GS2] Home measurement: [`docs/findings/F-0016-home-ip-warm-search-and-read-top.md:L1-L31`](https://github.com/RayenMlayeh/gsearch/blob/439b6ccc303a574e821e75b4c796383312678d3f/docs/findings/F-0016-home-ip-warm-search-and-read-top.md?plain=1#L1-L31)
- [GS3] Chrome refused: [`docs/findings/F-0001-cold-start-chrome-vs-camoufox.md:L7-L13`](https://github.com/RayenMlayeh/gsearch/blob/439b6ccc303a574e821e75b4c796383312678d3f/docs/findings/F-0001-cold-start-chrome-vs-camoufox.md?plain=1#L7-L13)
- [SU1] google-surf-mcp: https://github.com/HarimxChoi/google-surf-mcp/issues/14
- [X1] Excluded, solves CAPTCHAs: [`src/google_search_mcp/server.py:L198`](https://github.com/engram-ae/noapi-google-search-mcp/blob/fe5a37f05725200c4a718e0c3255d476772ef153/src/google_search_mcp/server.py#L198)
- [X2] Excluded, described as working through a residential proxy: https://github.com/LearningCircuit/local-deep-research/issues/7238

**Wrappers**
- [V1] Vane: [`src/lib/searxng.ts:L22-L30`](https://github.com/ItzCrazyKns/Vane/blob/81b04e803e4b286f5be6b4a937d4d5904542b298/src/lib/searxng.ts#L22-L30)
- [L1] Local Deep Research: [`src/local_deep_research/defaults/default_settings.json:L2226-L2294`](https://github.com/LearningCircuit/local-deep-research/blob/bb7203bc57eae1f2f398c4eaaff8d30693f40042/src/local_deep_research/defaults/default_settings.json#L2226-L2294)
- [GR1] GPT Researcher: [`gpt_researcher/config/variables/default.py:L4`](https://github.com/assafelovic/gpt-researcher/blob/972de01cdb27dd5008f165d54cf813189b2a2d2e/gpt_researcher/config/variables/default.py#L4)
- [MO1] Morphic: [`lib/tools/search/providers/index.ts:L14`](https://github.com/miurla/morphic/blob/3519a783427e437ffaa6755fe3d337116677d363/lib/tools/search/providers/index.ts#L14)
- [S1] SearCrawl: [`compose.yaml:L2-L3`](https://github.com/Bclound/searCrawl/blob/daa7c98ae38d748bf8c9f0a15f0f8f2db6f96208/compose.yaml#L2-L3)
- [S2] searxNcrawl: [`crawler/mcp_server.py:L24`](https://github.com/DasDigitaleMomentum/searxNcrawl/blob/e955cb0cadc05df8889ece4e2442af8ee58baa2b/crawler/mcp_server.py#L24)
- [S3] searxng-mcp: [`src/config.ts:L4`](https://github.com/TadMSTR/searxng-mcp/blob/a8aa4f85363cddb9b31456d86b74abf0c94d35aa/src/config.ts#L4)
- [S4] AgentSearch: [`docker-compose.yml:L27-L28`](https://github.com/brcrusoe72/agent-search/blob/448da6e644384e356e245da75135fbc0278f889c/docker-compose.yml#L27-L28) and [`app/browser_search.py:L13-L16`](https://github.com/brcrusoe72/agent-search/blob/448da6e644384e356e245da75135fbc0278f889c/app/browser_search.py#L13-L16)
- [K1] Kindly: [`src/kindly_web_search_mcp_server/search/__init__.py:L140-L168`](https://github.com/Shelpuk-AI-Technology-Consulting/kindly-web-search-mcp-server/blob/b74161f06791a8521f6b3b2276ad8a0e3ee4c48b/src/kindly_web_search_mcp_server/search/__init__.py#L140-L168)
- [A1] Agent-Reach: [`agent_reach/channels/web.py:L32`](https://github.com/Panniantong/Agent-Reach/blob/aa2aaa64a20200087d14527c0c9c08c230847227/agent_reach/channels/web.py#L32)
- [DD1] ddgs identity: [`ddgs/http_client.py:L53-L58`](https://github.com/deedy5/ddgs/blob/8e74959141106702645020dcb853c6453b5e5195/ddgs/http_client.py#L53-L58); disabled engines: [`ddgs/engines/bing.py:L34`](https://github.com/deedy5/ddgs/blob/8e74959141106702645020dcb853c6453b5e5195/ddgs/engines/bing.py#L34)
- [DD2] ddgs, every engine empty: https://github.com/deedy5/ddgs/issues/498
- [OW1] open-webSearch: [`src/engines/exa/exa.ts:L50`](https://github.com/Aas-ee/open-webSearch/blob/2562c9233a945c18fa9d08b7e450ca218a8853b6/src/engines/exa/exa.ts#L50) and [`src/engines/bing/bing.ts:L10`](https://github.com/Aas-ee/open-webSearch/blob/2562c9233a945c18fa9d08b7e450ca218a8853b6/src/engines/bing/bing.ts#L10)
- [WH] Whoogle: https://github.com/benbusby/whoogle-search

**Agent tools**
- [H1] OpenCode: [`packages/core/src/plugin/websearch/index.ts:L8-L15`](https://github.com/anomalyco/opencode/blob/d49e7fa4a1e2d8f56024d95f0ff9096a046fe187/packages/core/src/plugin/websearch/index.ts#L8-L15) and [`services/site/src/docs/content/websearch.mdx`](https://github.com/anomalyco/opencode/blob/d49e7fa4a1e2d8f56024d95f0ff9096a046fe187/services/site/src/docs/content/websearch.mdx)
- [H2] Hermes Agent: [`agent/web_search_registry.py:L61-L69`](https://github.com/NousResearch/hermes-agent/blob/c73b0bd33bd93e90d6bc113550aabd2707196305/agent/web_search_registry.py#L61-L69) and [`apps/docs/content/en/user-guide/features/web-search.md:L21-L43`](https://github.com/NousResearch/hermes-agent/blob/c73b0bd33bd93e90d6bc113550aabd2707196305/apps/docs/content/en/user-guide/features/web-search.md?plain=1#L21-L43)
- [H3] OpenClaw order: [`docs/tools/web.md:L180-L205`](https://github.com/openclaw/openclaw/blob/5798beae50265f38d3b40b6cc4dc59a28b7d1164/docs/tools/web.md?plain=1#L180-L205)
- [H4] OpenClaw on DuckDuckGo: [`docs/tools/duckduckgo-search.md:L12-L14`](https://github.com/openclaw/openclaw/blob/5798beae50265f38d3b40b6cc4dc59a28b7d1164/docs/tools/duckduckgo-search.md?plain=1#L12-L14)
- [H5] Codex: [`codex-rs/protocol/src/config_types.rs:L389-L395`](https://github.com/openai/codex/blob/3f187e92b4aa42749ed8f75e5bfc7d6d3639b361/codex-rs/protocol/src/config_types.rs#L389-L395)
- [H6] Gemini CLI: [`docs/tools/web-search.md`](https://github.com/google-gemini/gemini-cli/blob/153967b395520a79fb9c1839eaa47c0fb73764c0/docs/tools/web-search.md)
- [H7] Cline: [`apps/examples/desktop-app/webview/components/views/settings/web-search-provider-guidance.tsx:L21-L30`](https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/apps/examples/desktop-app/webview/components/views/settings/web-search-provider-guidance.tsx#L21-L30) and [`sdk/examples/plugins/web-search.ts:L1-L15`](https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/sdk/examples/plugins/web-search.ts#L1-L15)
- [H8] Goose: [`crates/goose/src/skills/builtins/web_search.md:L49`](https://github.com/aaif-goose/goose/blob/5e5728c80f64f8e89188adf3be82a3765d0f0f6f/crates/goose/src/skills/builtins/web_search.md?plain=1#L49)
- [H9] Open WebUI: [`backend/open_webui/config.py:L1199-L1208`](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/config.py#L1199-L1208)
- [H10] LibreChat: [`packages/data-provider/src/config.ts:L5575-L5580`](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/data-provider/src/config.ts#L5575-L5580) and [`librechat.example.yaml:L2271-L2273`](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/librechat.example.yaml#L2271-L2273)
- [H11] Pi: [`packages/coding-agent/src/core/tools/index.ts:L95`](https://github.com/earendil-works/pi/blob/892eaa99ee87bf50ab2a373ec71cc4beb10d422c/packages/coding-agent/src/core/tools/index.ts#L95)

**Terms and indexes**
- [T1] Google terms, effective 2026-07-30: https://policies.google.com/terms?hl=en-US&gl=US
- [T2] https://www.google.com/robots.txt
- [T3] Startpage terms, updated 2026-08-13: https://www.startpage.com/en/terms-of-service/
- [T4] Mojeek terms: https://www.mojeek.com/about/terms.html
- [T5] Microsoft Services Agreement: https://www.microsoft.com/en-us/servicesagreement
- [T6] DuckDuckGo use policy: https://duckduckgo.com/acceptable-use
- [T7] https://duckduckgo.com/robots.txt, https://html.duckduckgo.com/robots.txt, https://lite.duckduckgo.com/robots.txt
- [T8] https://search.brave.com/robots.txt
- [T9] https://www.bing.com/robots.txt
- [M1] Mwmbl API terms: https://developer.mwmbl.org/terms/
- [M2] Marginalia API: https://about.marginalia-search.com/article/api/
- [OWI] Open Web Index, 2026-04-04: https://openwebsearch.eu/title-42-months-in-the-making-openwebsearch-eu-project-end-results-look-promising/

[wigolo]: https://github.com/KnockOutEZ/wigolo
[donsetch]: https://github.com/dondai44423/donsetch
[rustxng]: https://github.com/RustXNG/RustXNG
[firecrawl]: https://github.com/firecrawl/firecrawl
[fclocal]: https://github.com/firecrawl/firecrawl/tree/main/apps/local
[crw]: https://github.com/fastcrw/crw
[grokto]: https://github.com/groktopus/groktocrawl
[slop]: https://github.com/Magnus919/SlopSearX
[openserp]: https://github.com/karust/openserp
[forage]: https://github.com/aldemaroc/forage
[degoog]: https://github.com/degoog-org/degoog
[vane]: https://github.com/ItzCrazyKns/Vane
[ldr]: https://github.com/LearningCircuit/local-deep-research
[gptr]: https://github.com/assafelovic/gpt-researcher
[morphic]: https://github.com/miurla/morphic
[searcrawl]: https://github.com/Bclound/searCrawl
[searxncrawl]: https://github.com/DasDigitaleMomentum/searxNcrawl
[tadmstr]: https://github.com/TadMSTR/searxng-mcp
[agentsearch]: https://github.com/brcrusoe72/agent-search
[kindly]: https://github.com/Shelpuk-AI-Technology-Consulting/kindly-web-search-mcp-server
[search2ai]: https://github.com/fatwang2/search2ai
[reach]: https://github.com/Panniantong/Agent-Reach
[ddgs]: https://github.com/deedy5/ddgs
[mcpsurfr]: https://github.com/nkapila6/mcpsurfr
[ows]: https://github.com/Aas-ee/open-webSearch
[websurfx]: https://github.com/neon-mmd/websurfx
[svipall]: https://github.com/illien-dev/svipall
[crawl4ai]: https://github.com/unclecode/crawl4ai
[gsearch]: https://github.com/RayenMlayeh/gsearch
[surf]: https://github.com/HarimxChoi/google-surf-mcp
