# Research: supported sources of web search results

- **Date:** 2026-12-22
- **Question:** Which supported sources of web search results (URL, title, snippet, for a program, without scraping) exist today, and which are the best primary and fallback for a single-household service that makes about 1,000 to 10,000 searches a month?

Every price, limit and term below was read on the vendor's own page on 2026-12-22 unless it is marked otherwise. No account was created and no search API was called, so **result quality is not tested here**. Prices are in USD, without tax, unless marked.

## Key findings

1. **Recommended primary: Parallel Search API, mode `fast`, on the EU endpoint.** $1 per 1,000 requests with 10 results each [P1]; $5 of free credit every month for an account with a card, which covers 5,000 `fast` requests [P2]; 600 requests a minute [P3]. The EU endpoint `https://eu.parallel.ai` does not retain request or response content, costs the same and needs no enterprise agreement [P4]. It is the only low-cost candidate found with no content retention on a self-service account.
2. **Recommended fallback: Brave Search API.** $5 per 1,000 requests with $5 of free credit every month (1,000 requests), 50 requests a second [B1]; answers every query from its own index and does not use Google or Bing [B2]. Query records are kept for up to 90 days [B3].
3. **SearXNG already ships an engine for both, so no engine code is needed.** `parallelapi` was merged on 2026-12-20; the first image that contains it is `searxng/searxng:2026.12.20-7338ddb46` [S1][S2]. `braveapi` is older [S3].
4. **The time filter of SearXNG's `braveapi` engine does not work today.** The engine sends `time_range=past_month`; Brave documents only `freshness` with `pd`, `pw`, `pm`, `py` [B4][S3]. Issue #6997 is open and reports results up to 949 days old with a one-month filter [S4]. Thorondor passes `freshness` through as `time_range`, so it would be ignored without an error. SearXNG's generic `json_engine` can call Brave correctly by configuration alone (see [Configuration](#configuration)).
5. **Enabling two engines in SearXNG is not failover.** SearXNG sends each query to every enabled engine, and Thorondor does not name engines in its request (`orchestrator/clients/searxng_client.py`, `_search_params`). Both providers are then billed for every query. Real failover needs a small change in Thorondor: ask for the primary with `engines=`, and ask for the fallback only on failure or an empty result.
6. **Google's and Microsoft's own offers do not fit.** The Google Custom Search JSON API is closed to new customers and ends on 2027-01-01 [G1]. The terms of Grounding with Google Search forbid "using Links to identify destination pages for crawling or scraping" [G2], which is what Thorondor does. The Bing Search APIs were retired on 2025-08-11 [M1]; their successor, Microsoft Web IQ, costs $7 per 1,000 calls [M2] and forbids storing content or using links for crawling as a substitute for the service [M3].
7. **No independent open index can be the main source for one household server.** Open Web Index offers its data for research and development only, Stract's repository is archived, and Common Crawl publishes 434 TiB a month without a search service. Mwmbl and Marginalia have usable APIs but small or specialised indexes; they can only add results.
8. **One sub-query is one billed request.** Without `decompose` a search makes one request. With it, the planner can return up to three sub-queries (ADR 0109), so the bill can be up to three times the figures below.

## Constraints, options, and trade-offs

### Comparison

"SearXNG" means an engine that uses the official API in the upstream `master` branch at commit `3d7dbb6a3` (2026-12-22). Cost columns include recurring free credit and exclude one-time credit. They count requests, not searches with sub-queries.

| Provider | Price per 1,000 | Free allowance | Limit | Index | SearXNG | 1,000 / month | 5,000 | 10,000 |
|---|---|---|---|---|---|---|---|---|
| **Parallel `fast`** | $1 | $5 a month, card needed | 600/min | Own | Yes, `parallelapi` | $0 | $0 | $5 |
| Parallel `basic` | $5 | same credit | 600/min | Own | Yes | $0 | $20 | $45 |
| **Brave Search** | $5 | $5 a month, card needed | 50/s | Own | Yes, `braveapi`, time filter broken | $0 | $20 | $45 |
| Keenable | $4 after the allowance | 100,000 requests a month with a key; also works without a key | 10/s with a key | Own | Yes, `keenable`, no time filter | $0 | $0 | $0 |
| Exa `lite`, `instant` | $4 | $10 a month on the free plan | 10/s | Own | Yes, `exaapi` (`instant`, not `lite`) | $0 | $10 to $20 (1) | $30 to $40 (1) |
| Exa `auto` | $7 | same | 10/s | Own | Yes | $0 | $25 to $35 (1) | $60 to $70 (1) |
| Perplexity Search, fast | $1 | None found | 1/s on the first tier | Own ("Perplexity's web index") | No | $1 | $5 | $10 |
| Perplexity Search, standard | $5 | None found | 1/s on the first tier | Own | No | $5 | $25 | $50 |
| Jina `s.jina.ai` | $0.50 (10,000 tokens a request at $0.05 per 1M) | 10M tokens once | 100/min | Not verified | Yes, `jina` | $0.50 (2) | $2.50 (2) | $5 (2) |
| Mojeek | £2, or £3 with storage rights | One-time credit | 5/s | Own, over 9 billion pages | No; `mojeek` scrapes. `json_engine` fits | £2 | £10 | £20 |
| Linkup `standard` | $5 | $20 a month for "eligible" accounts with a professional e-mail | 10/s | Own | No | $5 | $25 | $50 |
| You.com | $5, up to 100 results | $100 once, expires after 90 days; 100 a day through MCP | 10/s | Own; without ZDR, use of Google or Bing is not excluded | No | $5 | $25 | $50 |
| Tavily `basic` | $8 | 1,000 a month | 100/min free, 1,000/min paid | Own, plus third-party providers in "limited situations" | No, PR #6499 open | $0 | $32 | $72 |
| Kagi | $12 | None found | Not published | Mix of its own indexes and "all major search result providers" | Yes, `kagi` | $12 | $60 | $120 |
| Firecrawl search | 2 credits per 10 results | 1,000 credits a month | 10/min free, 100/min Hobby | Not verified | No | $5 | $19 | $29 |
| Serper | $1, sold as 50,000 credits for $50, valid 6 months | 2,500 once | 50/s | Scraped Google | No | about $8 (3) | about $8 (3) | $10 (3) |
| DataForSEO, Live | $4, or $2 without the poisoned-result check | None found | Not checked | Scraped Google and others | No | $4 (4) | $20 (4) | $40 (4) |
| SerpApi | $25, $75, $150 plans | 250 a month | 200 to 3,000/hour | Scraped Google and others | No | $25 | $75 | $150 |
| OpenRouter web plugin | Parallel `fast` $1; Exa $7; Perplexity $5; Firecrawl $5 plus $12.50 per 1,000 results | None | Not checked | Resold | No | $1 plus model tokens | $5 plus tokens | $10 plus tokens |
| Microsoft Web IQ | $7 | None found | 15/s | Bing | No | $7 | $35 | $70 |
| Gemini grounding | $14 per 1,000 search queries | 5,000 a month (Gemini 3 and 4 models) | Not checked | Google | No | $0 plus tokens | $0 plus tokens | $70 plus tokens |

1. The free plan gives $10 a month. Whether the paid Developer plan keeps that credit is not stated, so both ends are shown.
2. Rate taken from the smallest paid pack, 1 billion tokens for $50, which is bought in advance.
3. $50 every six months, or every five months at 10,000 a month.
4. The minimum top-up is $50; the balance does not expire.

### Filters, results and data handling

| Provider | Results per request | Time range | Language and country | Retention and use of queries | Terms that matter here |
|---|---|---|---|---|---|
| Parallel | 10 included, 20 at most ($1 per 1,000 extra) | `after_date` | 37 country codes for `location`; no language field. `turbo` supports only English and Japanese; `basic` and `advanced` are recommended for wider language coverage; `fast` is **not documented** | EU endpoint: content not retained. Default endpoint: may be used to improve and train its models | No databases or data resale from output; no training data; no reuse of earlier output to avoid new calls |
| Brave | 20, ten pages | `freshness`: day, week, month, year or a date range | `country`, `search_lang` (default `en`) | Up to 90 days; zero retention only on Enterprise | No storage beyond transient; no redistribution; results may not be used to "create, evaluate, train, re-train, fine-tune, benchmark" AI models or services; attribution optional |
| Keenable | 50 at most | `published_after`, `published_before` | None found | Query, results and IP address are stored with no fixed period; ZDR is an Enterprise policy | "For your personal use only", no commercial purposes; benchmark results may not be given to third parties |
| Exa | 10 included, 100 at most | Publication date | `userLocation` | Queries train its models; ZDR from the Growth plan ($1,000 a month, paid yearly) | No competitive product; no copying or redistribution beyond the documentation |
| Mojeek | 10, or 40 on Business | `since`, `before` | Language and region boost, language restriction | 90 days; ZDR on request, for custom plans | RAG, agents and model evaluation are allowed by name; cache for 1 hour without storage rights; may be combined with other engines |
| Kagi | Not checked | `after` | Region | Not linked to the account; logs purged after 7 days, sampled errors after 90 | Sending results to an AI model is allowed by name; no storage beyond transient caching; no proxying of raw results as a standalone product |
| Perplexity | 20 | Date and recency filters | Language and country filters | No training by default; ZDR only by written agreement | Terms page refused the request (HTTP 403): **not verified** |
| Tavily | 20 | `time_range`, dates | `country` (boost) | Queries may be used for training and may go to third-party indexes such as Google | Internal business use |

Thorondor's design already fits the common ban on storing results: a search keeps no index (ADR 0132). The opt-in page cache stores pages that Thorondor fetched itself, not provider results.

### Why Parallel first and Brave second

- **Price at the stated volume.** Parallel `fast` costs $0 to $5 a month; Brave costs $0 to $45.
- **Privacy.** Only Parallel's EU endpoint offers no content retention without an enterprise contract. Kagi is the next best on paper and costs $12 per 1,000.
- **Time filter.** SearXNG's `parallelapi` maps day, week, month and year to `after_date` and returns publication dates. `braveapi` does not filter.
- **Independence.** They are two companies with two separate indexes, so one outage, block or price change does not stop discovery.
- **Against Parallel.** The SearXNG engine is two days old, and the language coverage of `fast` is undocumented. If `fast` is weak for other languages, `basic` has the same price as Brave and still has no retention on the EU endpoint.
- **Against Brave as primary.** It costs more and keeps queries for 90 days. Its terms make a quality evaluation of Thorondor on Brave results questionable.

### Cost of the recommendation

| Set-up | 1,000 | 5,000 | 10,000 |
|---|---|---|---|
| Parallel `fast`, Brave only on failure (up to 1,000 fallback requests a month) | $0 | $0 | $5 |
| Both engines on every query (what SearXNG does by default) | $0 | $20 | $50 |
| Parallel `basic`, Brave only on failure (up to 1,000) | $0 | $20 | $45 |
| Brave only | $0 | $20 | $45 |

Both free credits need a payment card. Set a spending limit where the vendor offers one.

### Other candidates

- **Keenable** is the cheapest candidate and works without an account through SearXNG's `keenable` engine. Its terms limit it to personal use and it stores queries and results with the IP address. It suits a smoke test or a default for users without a key, not private or paid work.
- **Exa** is a sound second choice for semantic queries. SearXNG's `exaapi` does not accept the current low-cost type `lite`; it accepts `instant`, a legacy type at the same $4 price.
- **Mojeek API** has the clearest permission for AI use. The SearXNG `mojeek` engine reads the public result page and does not use the API. `json_engine` can call the API because it is a GET request with the key in the URL. Errors arrive in the response body and not as an HTTP status, so SearXNG would show them as empty results.
- **Serper, SerpApi and DataForSEO** sell scraped Google results. DataForSEO states that Google "sometimes serves poisoned SERPs to automated requests" and charges for the check [D1]. Google sued SerpApi in December 2025, its complaint was dismissed twice, and it withdrew the case on 2026-12-17 **without prejudice**, so it can sue again [L1]. The legal and quality risk is not worth it when an own-index provider costs the same.
- **OpenRouter** resells Exa, Parallel, Perplexity and Firecrawl, but only as a plugin or tool of a chat completion. Every search also pays for a model call and returns results as citations. No direct search endpoint was found in its documentation index. Use the source provider instead.
- **SearXNG `google cse`** is not a supported source. It calls the public search widget with another site's identifier and is marked `use_official_api: False`.

### Independent indexes

| Project | State on 2026-12-22 | Realistic here? |
|---|---|---|
| Open Web Index | About 1 PB of open web data; "currently only available for research and development purposes" [O1]. Secondary summaries say it is delivered as daily shards behind a login, with no search API | No |
| Common Crawl plus own index | December 2026 crawl: 2.36 billion pages, 434 TiB uncompressed [O2]. Monthly, with no search service | No: storage, indexing, ranking and freshness are all missing |
| Stract | Repository archived, last push 2025-03-24 [O3]; stract.com now sells reputation monitoring | No, discontinued |
| Mwmbl | Live; 827 million pages, 17 active crawlers in 30 days [O4]; engine `mwmbl` in SearXNG | Extra results only |
| Marginalia | Live, one operator, "hundreds of millions of documents"; free non-commercial key by e-mail under CC-BY-NC-SA 4.0, paid commercial key [O5]; engine `marginalia` | Good extra source for small and technical sites |
| YaCy | Live software, last push 2026-12-11 [O6]; engine `yacy` | Only for a small set of sites that the operator crawls |

### Configuration

Not run against the live services. New engines are added under `engines:`; `keep_only` filters only SearXNG's default list, so it does not remove them.

```yaml
engines:
  - name: parallel
    engine: parallelapi
    shortcut: par
    base_url: https://eu.parallel.ai/v1/search
    api_key: "<key>"
    mode: fast
    results_per_page: 10
    timeout: 6.0

  - name: brave api
    engine: json_engine
    shortcut: brapi
    categories: [general]
    search_url: https://api.search.brave.com/res/v1/web/search?q={query}&count=20&text_decorations=false{time_range}
    headers:
      X-Subscription-Token: "<key>"
      Accept: application/json
    results_query: web/results
    url_query: url
    title_query: title
    content_query: description
    content_html_to_text: true
    time_range_support: true
    time_range_url: "&freshness={time_range_val}"
    time_range_map: {day: pd, week: pw, month: pm, year: py}
    timeout: 6.0
```

- SearXNG copies each engine setting onto the engine module, so `base_url` can point to the EU host [S5]. A new Parallel key takes about one hour to work there [P4].
- The `web/results` mapping was checked by running `json_engine`'s own query functions on a hand-written sample in Brave's documented shape. `json_engine` returns no publication date, so Thorondor would lose `published_at` for Brave results.
- Brave's `search_lang` defaults to `en` [B4], and neither `braveapi` nor the configuration above sets it. Thorondor sends no language to SearXNG. For other languages, add `&search_lang={lang}` to `search_url` and pass a language, or test the effect of the default first.
- `json_engine` puts the raw query into a POST body without JSON escaping. A query that contains `"` produces invalid JSON (reproduced locally). It is therefore safe for GET APIs (Brave, Mojeek) and unsafe for POST APIs (Perplexity, Linkup, Tavily).
- SearXNG reads engine keys from the settings file and has no environment variable for them [S6]. `searxng/settings.yml` is a tracked file, so the deployment must render the key into an untracked copy.
- ADRs affected: 0102 (seven engines), 0103 (API engines are the operator's choice). A direct adapter instead of SearXNG would also touch 0104.

### What would change this recommendation

- **A side-by-side test.** Run 50 to 100 representative queries on both free credits, in every language the agents use, and compare how many useful URLs each returns. If `fast` misses clearly more, use `basic`; if `basic` also loses, make Brave the primary. Read Brave's evaluation clause first.
- **Parallel changes** the monthly credit, the EU retention rule or the $1 price.
- **Paid client work is out of scope and queries are not sensitive.** Keenable then costs nothing at this volume.
- **Privacy outweighs cost.** Kagi is the alternative, at $12 to $120 a month.
- **Volume grows past about 50,000 requests a month.** Compare committed prices again.
- **SearXNG becomes a burden.** Both APIs are one HTTP call. A direct `SearchDiscovery` adapter would give true failover, correct time filters and no secret in a settings file.

## Open questions and unknowns

- Result quality and language coverage of every provider. No live call was made; vendor benchmarks were ignored.
- Languages supported by Parallel `fast`.
- Whether Parallel's default training licence has any effect on EU endpoint traffic. The contract grants it in general; the EU page says that content is not retained.
- Whether Exa's $10 monthly credit continues on the Developer plan.
- Who qualifies for Linkup's $20 monthly top-up.
- Perplexity API terms (HTTP 403) and its minimum credit purchase.
- Which indexes stand behind Firecrawl search and Jina search.
- How long Serper and Tavily keep queries. Their policies give no fixed period for them.
- The Open Web Index licence text and access steps. The documentation site needs JavaScript, so the table uses the project site and marks the rest as secondary.
- Whether Brave rejects or ignores the unknown `time_range` parameter. Issue #6997 reports that it is ignored; not tested here.

## Sources

All verified 2026-12-22.

**Parallel**
- [P1] https://docs.parallel.ai/getting-started/pricing.md and https://docs.parallel.ai/search/modes.md
- [P2] https://parallel.ai/blog/free-tier-parallel
- [P3] https://docs.parallel.ai/getting-started/rate-limits.md
- [P4] https://docs.parallel.ai/resources/eu-data-residency.md and https://parallel.ai/privacy-policy
- Filters: https://docs.parallel.ai/search/advanced-search-settings.md, https://docs.parallel.ai/search/source-policy.md
- Terms (effective 2026-11-10): https://parallel.ai/customer-terms

**Brave**
- [B1] https://api-dashboard.search.brave.com/documentation/pricing
- [B2] https://brave.com/search/api/
- [B3] https://api-dashboard.search.brave.com/documentation/resources/privacy-notice (updated 2026-11-03)
- [B4] https://api-dashboard.search.brave.com/api-reference/web/search/get
- Terms (updated 2026-09-01): https://api-dashboard.search.brave.com/documentation/resources/terms-of-service

**SearXNG**
- [S1] https://github.com/searxng/searxng/blob/master/searx/engines/parallelapi.py (added in PR #7032)
- [S2] https://hub.docker.com/r/searxng/searxng/tags
- [S3] https://github.com/searxng/searxng/blob/master/searx/engines/braveapi.py
- [S4] https://github.com/searxng/searxng/issues/6997
- [S5] https://github.com/searxng/searxng/blob/master/searx/engines/__init__.py
- [S6] https://github.com/searxng/searxng/blob/master/searx/settings_loader.py and https://github.com/searxng/searxng/blob/master/searx/settings_defaults.py
- Other engines read: `exaapi.py`, `kagi.py`, `keenable.py`, `jina.py`, `json_engine.py`, `google_cse.py`, `mojeek.py` in https://github.com/searxng/searxng/tree/master/searx/engines; Tavily: https://github.com/searxng/searxng/pull/6499

**Google and Microsoft**
- [G1] https://developers.google.com/custom-search/v1/overview (updated 2026-12-16)
- [G2] https://ai.google.dev/gemini-api/terms; price: https://cloud.google.com/vertex-ai/generative-ai/pricing
- [M1] https://learn.microsoft.com/en-us/previous-versions/bing/search-apis/
- [M2] https://www.microsoft.com/en-us/webiq and https://learn.microsoft.com/en-us/web-iq/resources/faq; Grounding with Bing ($14 per 1,000, only inside Azure AI Foundry and Azure AI Search): https://www.microsoft.com/en-us/bing/apis
- [M3] https://www.microsoft.com/en-us/webiq/webiq-legal

**Other APIs**
- Keenable: https://docs.keenable.ai/pricing.md, https://docs.keenable.ai/rate-limits.md, https://docs.keenable.ai/data-privacy.md, https://docs.keenable.ai/api-reference/search.md, https://keenable.ai/terms (revised 2026-10-03)
- Exa: https://exa.ai/docs/admin/pricing.md, https://exa.ai/docs/admin/billing.md, https://exa.ai/docs/search/quickstart.md, https://exa.ai/docs/admin/security/zero-data-retention.md, https://exa.ai/privacy-policy, https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf
- Perplexity: https://docs.perplexity.ai/docs/getting-started/pricing.md, https://docs.perplexity.ai/docs/admin/rate-limits-usage-tiers.md, https://docs.perplexity.ai/docs/search/overview.md, https://docs.perplexity.ai/docs/resources/privacy-security.md
- Jina: https://jina.ai/llms-full.txt
- Mojeek: https://www.mojeek.com/services/search/web-search-api/, https://www.mojeek.com/about/legal/api-terms.html, https://docs.mojeek.com/request-parameters, https://docs.mojeek.com/json-response, https://www.mojeek.com/about/
- Linkup: https://docs.linkup.so/pages/documentation/platform/pricing.md, https://docs.linkup.so/pages/documentation/platform/rate-limits.md, https://docs.linkup.so/pages/documentation/platform/premium-sources.md
- You.com: https://you.com/pricing/web-search-apis, https://you.com/docs/administration/billing.md, https://you.com/docs/rate-limits.md, https://you.com/docs/administration/zero-data-retention.md
- Tavily: https://docs.tavily.com/documentation/api-credits, https://docs.tavily.com/documentation/rate-limits.md, https://docs.tavily.com/documentation/api-reference/endpoint/search.md, https://www.tavily.com/terms, https://www.tavily.com/privacy
- Kagi: https://kagi.com/api/pricing, https://kagi.com/privacy/api (updated 2026-09-22), https://kagi.com/privacy, https://help.kagi.com/kagi/search-details/search-sources.html
- Firecrawl: https://www.firecrawl.dev/pricing, https://docs.firecrawl.dev/rate-limits.md
- Serper: https://serper.dev/, https://serper.dev/terms
- [D1] DataForSEO: https://dataforseo.com/pricing/google-serp/google-organic-serp-api, https://dataforseo.com/pricing
- SerpApi: https://serpapi.com/pricing
- OpenRouter: https://openrouter.ai/docs/guides/features/plugins/web-search.md, https://openrouter.ai/docs/guides/features/server-tools/web-search.md
- [L1] Google LLC v. SerpApi, LLC, 4:25-cv-10826 (N.D. Cal.), Dkt. 66, notice of voluntary dismissal: https://storage.courtlistener.com/recap/gov.uscourts.cand.461513/gov.uscourts.cand.461513.66.0.pdf; the two dismissals: https://serpapi.com/blog/court-dismisses-googles-amended-complaint-against-serpapi/

**Independent indexes**
- [O1] https://openwebsearch.eu/ and https://openwebsearch.eu/open-webindex/
- [O2] https://commoncrawl.org/blog
- [O3] https://github.com/StractOrg/stract and https://stract.com/
- [O4] https://mwmbl.org/stats
- [O5] https://about.marginalia-search.com/article/api/ and https://about.marginalia-search.com/article/about/
- [O6] https://github.com/yacy/yacy_search_server
