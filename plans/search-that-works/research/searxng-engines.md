# Research: why the SearXNG engines refuse Thorondor, and which sources permit it

- **Date:** 2026-12-22
- **Question:** Why do the seven engines of `searxng/settings.yml` refuse a private SearXNG on one home address, is that fixed after SearXNG `2026.8.22-9fea41204`, what do the maintainers recommend, which engines permit programs, and is another metasearch front end less blocked?

Method: reading only. SearXNG was read at two commits: `9fea41204` (the pinned image) and `3d7dbb6a3` (newest, 2026-12-22). No engine received a test query. Every link was verified 2026-12-22.

Evidence labels:

- **Proven**: shown by the source code, by a merged fix that a maintainer confirmed, or by a controlled comparison.
- **Reported**: measured by one person and not confirmed.
- **Inference**: concluded here from the two above.

## Key findings

1. **The pinned image is two weeks older than the change that matters most.** On 2026-09-04 SearXNG replaced its HTTP client `httpx` with `curl_cffi`, which copies the TLS and HTTP fingerprint of a browser ([PR #6620][p6620]). The pinned digest `sha256:11a9b34c…` in `docker-compose.yml:165` is `2026.8.22-9fea41204` and still uses `httpx`.
2. **The main cause is the shape of the client, not the request rate.** Upstream comparisons on one address changed only how the client presents itself and turned refusals into results for DuckDuckGo, Brave and Qwant. The log agrees: the first search after weeks of silence is refused, so rate does not explain it.
3. **Thorondor triggers two failures itself, because it sends no language.** `orchestrator/clients/searxng_client.py:19-30` sends no `language`, and its HTTP library adds no `Accept-Language` ([httpx][httpx]), so SearXNG uses `all` ([webadapter.py L266-L267][webadapter]).
   - DuckDuckGo then gets `kl=wt-wt`. A maintainer confirmed that `all` ended in a CAPTCHA on every instance he tested ([#6779][c6779]).
   - Bing then gets no market. One reporter measured 0 of 4 relevant answers without a market and 4 of 4 with one ([#6944][i6944]).
4. **Upgrading helps but does not make the seven engines reliable.** In the newest version `startpage` and `mojeek` are off by default because they demand a proof-of-work challenge, `brave` returns encrypted links instead of result addresses, `bing` still returns unrelated pages, and `duckduckgo` was reported blocked again on 2026-12-17 and 2026-12-20.
5. **Every metasearch front end meets the same limit.** Whoogle ended on 2026-07-24 because Google closed its access. No project publishes a measurement that shows it is blocked less.
6. **No credible evidence was found that scraping several major engines from one home address is reliable in late 2026.** Fixes hold for weeks. Brave worked again on 2026-09-04, failed by 2026-10-05, was fixed on 2026-10-19 and failed again on 2026-11-19.
7. **Reliable sources exist, but most general ones need a key.** SearXNG ships engines for the official APIs of Brave, Exa, Kagi, Marginalia, Jina, Parallel and Yandex, and more than 20 vertical engines that need no key.

## Cause and state per engine

"Running" is `9fea41204`; "newest" is `3d7dbb6a3`.

| Engine | Why it refuses | Evidence | Known upstream | Fixed in the newest version? |
|---|---|---|---|---|
| `duckduckgo` | It answers HTTP 202 with a challenge form. The trigger is the combination of fingerprint, headers and region | **Proven:** same network, Chrome fingerprint 0/13, Firefox 13/13 ([#6931][i6931], [PR #6946][p6946]), although one maintainer still got results with Chrome; `kl=wt-wt` fails ([#6779][c6779]). **Reported:** the header `Sec-Fetch-User: ?1`, still sent, is a trigger ([#7068][i7068]). **Guess:** the weight of address reputation; the engine's own notes say the address is blocked but that the mechanism is "not fully known" ([duckduckgo.py L117-L127][ddg]) | [#6596][i6596], [#6779][i6779], [#6986][i6986] closed; [#7068][i7068], [PR #7037][p7037] open | Partly. Fixes on 2026-09-04, 2026-11-15 and 2026-12-06. Failure reported again on 2026-12-17 ([#6596][c6596]) and 2026-12-20 ([#7037][c7037]). `duckduckgo web` is broken ([#7028][i7028]) |
| `qwant` | It is protected by DataDome. `qwant.py:183` is the challenge answer, `:185` is HTTP 403 | **Proven:** 403 on every web search until the query string, headers and header order matched a browser ([#6885][i6885], [PR #6894][p6894]). **Reported:** fabricated results for blocked addresses or countries ([#6358][i6358]) | [#3929][i3929], [#6885][i6885] closed; [#6358][i6358] open | Partly, 2026-11-01. The author states that "initial searches must be run twice": the first gets a CAPTCHA and a cookie, the second works |
| `startpage` | It demands an Anubis proof of work on search. It also redirects to its CAPTCHA page (`startpage.py:209`) or serves a page without the `sc` field (`:219`) | **Proven:** the challenge exists, and the maintainer found "no way to get around this with any impersonate" ([PR #6669][p6669]). **Reported:** several users got no CAPTCHA in Firefox on the same address ([#6520][i6520]); one Chrome profile is blocked while others pass, on a residential line ([#7047][i7047]) | [#6520][i6520] closed; [#7034][i7034], [#7047][i7047] open | No. Set to `inactive: true`; a built-in solver runs only if the operator turns the engine on, and two open issues say it still fails |
| `brave` | HTTP 429 without earlier traffic | **Proven:** with a Chrome fingerprint, `Accept-Encoding: gzip, deflate` gives 429 and leaving it out gives 200 ([#6819][c6819]). The running version sends that header ([brave.py L215][braveold]) and has no browser fingerprint. **Reported:** a small burst limit per address also exists ([#6819][c6819]) | [#4653][i4653], [#6819][i6819] closed; [#6967][i6967] open | The 429 is fixed (2026-10-19). The results are not usable: since November links arrive as `http://go/v1/…` ([#6967][i6967]), a measure Brave took against scrapers ([Brave][brave-blog]). `disabled: true` since 2026-11-20; [PR #7035][p7035] is open |
| `yep` | The API requires a header that the engine did not send, and later changed | **Proven:** a maintainer added `x-csrf-protection` "to bypass botdetection" ([PR #6845][p6845]). **Reported:** HTTP 404 on 2026-11-13 ([#6931][i6931]) and, from two networks and plain `curl`, on 2026-11-17 ([#6961][i6961]) | [#6961][i6961] closed for its form, not for a fix | Partly, 2026-10-16. No commit after the 404 report. Public instances show 5 %, 45 % and 100 % errors |
| `mojeek` | Automated use is forbidden, there is a request budget per address, and an ALTCHA proof of work | **Reported:** about 10 requests, then 403; headers made no difference; residential IPv4 ([#4307][c4307]). **Proven:** a maintainer saw the challenge "no matter the IP" and 0 results before his change ([PR #6696][p6696]). **Inference:** the running version returns nothing without an error, which fits only 2 logged errors | [#4307][i4307] open; [#7048][i7048] asks for the official API | No. Set to `inactive: true`; a built-in solver runs only if the operator turns the engine on |
| `bing` | It does not refuse. It answers HTTP 200 with pages unrelated to the query | **Proven:** maintainers reproduced it and reopened the issue ([#4964][i4964]). **Reported:** the missing market is the cause and the fingerprint is not ([#6944][i6944]). **Guess:** hidden rate limiting. A maintainer says a fix for one address breaks another ([PR #6671][c6671]) | [#4964][i4964] open since 2025-07 | No. The change of 2026-09-11 sends a market except for `us`, `cn`, `ru` and `all` ([bing.py L84-L88][bing]). Unrelated results reported again on 2026-12-04 |

The causes the question asked about:

| Cause | Verdict |
|---|---|
| TLS or HTTP fingerprint | **Proven** for DuckDuckGo; confirmed by maintainers for Brave |
| Headers, cookies, tokens | **Proven** for Brave, Qwant and Yep. Qwant keeps a `datadome` cookie between requests |
| Request rate | Excluded for a first request after silence. It exists as a second limit at Brave and Mojeek |
| Address reputation | Not proven for this instance. In several reports a browser on the same address was not challenged |
| IPv6 or IPv4 | Not a cause. The hosts used for DuckDuckGo, Qwant, Startpage and Mojeek, and the Brave API, have no IPv6 address (public DNS, 2026-12-22). Only `search.brave.com`, `api.yep.com` and `www.bing.com` have one |

### What public instances show

[searx.space][searxspace] publishes data for public instances; the snapshot is 2026-12-22 15:44 UTC. **Inference:** these instances serve many users and many probably run in data centers, so a private instance at home may do better.

| Engine | Error rate per reporting instance |
|---|---|
| `startpage` | 100 % on 6 of 6 |
| `qwant` | 95-100 % on 4 |
| `mojeek` | 35 %, then 100 % on 4 |
| `brave` | 30-95 % on 5 |
| `duckduckgo` | 45-100 % on 6 |
| `yep` | 5 %, 45 %, 100 % |
| `bing` | 0 % on 1 (errors only; relevance is not measured) |
| `wikipedia` | 0-5 % on 5 |

In its search test, 33 of 74 instances returned no result from any engine except the wiki engines. The test uses each instance's default engines, so an engine that is off by default cannot appear.

## What the maintainers recommend

The documentation has no recipe for keeping a private instance unblocked. It documents each setting:

| Setting | Documented behavior | Use for one home address |
|---|---|---|
| `outgoing.enable_http2` | On by default. HTTP/3 is opt-in per engine and ignored behind a proxy ([outgoing][d-out]) | Leave the default. Engines set what they need; `startpage` turns HTTP/2 off itself |
| `outgoing.retries` | Each retry uses another proxy and source address. Default 0 | None: there is no second address |
| `outgoing.source_ips` | For hosts with several addresses; accepts IPv6 networks | None for the hosts without IPv6. Mixing both families makes IPv4-only engines fail every other request unless they set `network: ipv4` ([#6833][i6833]) |
| `outgoing.using_tor_proxy`, `proxies` | Route the requests through Tor or a proxy | Not recommended anywhere as a cure for blocking |
| `search.suspended_times` | Seconds an engine rests after an error. The page lists 86400, 86400 and 3600 for access denied, CAPTCHA and 429 ([search][d-search]); the shipped file sets 180, 3600 and 180 ([settings.yml L69-L81][settings]) | Little effect at a few searches a day. DuckDuckGo hard-codes 0 seconds |
| `search.ban_time_on_fail` | Rest after other errors: 5 seconds, limited by `max_ban_time_on_fail`. It does not grow with repeated errors ([abstract.py L99-L102][abstract]) | Leave the default |
| `general.contact_url` | Required by Wikidata and other services ([general][d-general]) | Set it if the Wikimedia engines are enabled |
| Solving a CAPTCHA by hand from the server's address | Documented ([page][d-captcha]) | A maintainer suspects it no longer works, because the browser and SearXNG have different fingerprints ([#6520][c6520]) |

- **Impersonation.** Adopted for all engines since 2026-09-04, with Chrome as the default ([client.py L19][client]). There is deliberately no global setting for it ([#6931][i6931]).
- **Versions.** SearXNG is a rolling release: "each commit to the master branch is a release" ([maintenance][d-update]). A tag is `<year>.<month>.<day>-<commit>`. GitHub holds no releases or tags.
- **Newest image on 2026-12-22:** `searxng/searxng:2026.12.22-3d7dbb6a3`, `sha256:56b2e6d3c3d1ba7dc91d85404a84fadf9138e7ccb88bdd55571f2840390354e6` ([Docker Hub][hub]). Several images can appear in one day.

## Sources that permit programs

"Pinned" says whether the running image has the engine. Settings are those of the newest version ([settings.yml][settings]). An engine marked `inactive` needs `inactive: false`; every keyed engine is marked so. A note without a link comes from the engine's source.

### General web

| Engine (module) | Key | Category | Pinned | Notes |
|---|---|---|---|---|
| `braveapi` | Yes | general, web | Yes | Own index. $5 per 1,000 requests with $5 of free credit a month, so about 1,000 free requests ([Brave][brave-api]). The terms forbid storing or caching results beyond transient use ([terms][brave-terms]). Two request bugs were fixed on 2026-09-07 and 2026-11-02. The time filter is ignored ([#6997][i6997]) |
| `exaapi` | Yes | general, web | Yes | From $4 per 1,000 requests; $10 of free credit a month ([Exa][exa]). The date filter works since 2026-11-17 |
| `kagi` | Yes | general, web, news | Yes | Commented out in the shipped file; pay per use ([Kagi][kagi]) |
| `marginalia` | Yes | general, blogs | Yes | Small independent index. The key is free for non-commercial use under CC-BY-NC-SA 4.0; the shared key `public` often hits its limit ([Marginalia][marginalia]) |
| `keenable` | Optional | general | Yes | Works without a key, with a limit per address that may change; 100,000 free requests a month with a key ([Keenable][keenable]) |
| `mwmbl` | No | general | Yes | Small non-profit index. Sends a proper User-Agent since 2026-11-19 |
| `jina` | Yes | general | Yes | Own index by default |
| `yandex api` (`yandex_api`) | Yes | general, web | Yes | Also needs a folder ID |
| `parallelapi` | Yes | general, web | No, added 2026-12-20 | $1-$5 per 1,000 requests ([Parallel][parallel]) |
| `readerfunded` | Optional | general, web | No, added 2026-11-02 | 120 requests a minute without a key; small index of reader-funded sites |
| `purili` | No | general, images, news | No, added 2026-11-20 | Public API without a key; index quality not checked |
| `wikipedia`, `wikidata` | No | general | Yes | Infobox by default; `display_type` adds results to the list. Need `contact_url` |

### Vertical, without a key

| Engine (module) | Category | Notes |
|---|---|---|
| `stackoverflow`, `superuser`, `askubuntu` (`stackexchange`) | it, q&a | Quota per address; the engine sends no key ([docs][se]) |
| `github` | it, repos | Repositories only; 10 requests a minute without a token ([docs][gh]) |
| `github code` (`github_code`) | code | `inactive`. GitHub requires a token for code search |
| `gitlab`, `codeberg` (`gitea`) | it, repos | Disabled by default |
| `hackernews` | it | Algolia API; disabled by default |
| `huggingface`, and its datasets and spaces | it, repos | Disabled by default |
| `docker hub` (`docker_hub`), `crates.io` (`crates`), `pkg.go.dev` (`pkg_go_dev`), `packagist` (`json_engine`), `metacpan`, `hex` | it, packages | Only `docker hub` is on by default |
| `nuget`, `ecosystems` | it, packages | Not in the pinned image. `ecosystems` covers many registries, including npm and PyPI |
| `arxiv` | science | At most one request every three seconds ([terms][arxiv]) |
| `crossref` | science | Public: 1 query a second; 3 with an email address ([docs][crossref]). Disabled by default |
| `openalex` | science | Works without a key; a free key raises the daily budget tenfold ([docs][openalex]), but the engine sends only `mailto`. Disabled by default |
| `pubmed` | science | NCBI E-utilities |
| `europepmc` | science | Not in the pinned image |
| `wikinews`, `wiktionary`, `gentoo` and other wikis (`mediawiki`) | news, dictionaries, it | MediaWiki API |
| `lemmy`, `mastodon`, `discourse` | social media, it | Instance APIs |

With a key: `core.ac.uk` (`core`), `springer nature` (`springer`), `astrophysics data system`, `wolframalpha_api`, `youtube_api`.

### Not what they seem, or missing

- `google cse` (`google_cse`) is not an official API. It uses the search ID of a third-party site ([google_cse.py L44][cse]). Google's own Custom Search JSON API is closed to new customers and ends on 2027-01-01 ([Google][gcse]).
- `semantic scholar` is marked as official but calls the website's internal address, not the public API ([semantic_scholar.py L51][s2]).
- `npm` uses the third party `npms.io`. `pypi`, `rubygems` and `pub.dev` read HTML pages. `mdn` uses an undocumented address of the site.
- `reddit` was removed on 2026-07-30 because it requires authentication ([commit][reddit]).
- Tavily has an open pull request ([PR #6499][p6499]). No engine exists for Serper.
- Mojeek sells an official API from £2 per 1,000 requests ([Mojeek][mojeek-api]). No engine exists, and the generic `json_engine` cannot read its answer because of a bug ([#7048][i7048]).
- Yep sells an official API: $15 of free credit, then pay as you go, with its own key and address ([Ahrefs][yep]). The SearXNG engine `yep` does not use it.
- The Bing Search APIs were retired on 2025-08-11 ([Microsoft][bing-ret]).

## Alternatives to SearXNG

| Project | State on 2026-12-22 | Blocking |
|---|---|---|
| [Whoogle][whoogle] | Archived | "No longer returns search results" since 2026-07-24 |
| [4get][fourget] | Active, last commit 2026-12-15 | Same engines. Its README lists rotating proxies per engine and says it "breaks all the time". It follows Brave's encrypted links |
| [Degoog][degoog] | Active, last push 2026-12-21 | Same failures: Brave 429, then encrypted links ([#422][dg422]); Startpage unreadable ([#239][dg239]) |
| [LibreY][librey] | Last push 2026-06-10 | "No results anymore" open since 2023 |
| [websurfx][websurfx] | Active, last push 2026-12-01 | "No results on simple searches" open since 2025-05 |
| Hister, now [Nogon][nogon] | Active | Not a metasearch. It indexes pages the user visits, so no engine blocks it. It has optional semantic search and an MCP server |

Operator reports from home addresses disagree with each other:

- **Against:** on a residential line with a March version, 8 of 16 lesser-known engines answered while the large ones refused ([report][gist]).
- **Against:** on another home address, Google, Brave, Startpage, Qwant and Mojeek returned nothing. Google and Brave recovered with SearXNG 2026.9.3, and Google broke again later ([report][homelab]).
- **For:** nine days of steady use without a fingerprint CAPTCHA after adding impersonation ([PR #5476][c5476]).
- **For:** a maintainer saw about 90 % reliability for DuckDuckGo in September ([#6779][c6779b]).

## Constraints, options, and trade-offs

### Terms of the engines

| Engine | Position on automated access |
|---|---|
| Mojeek | Forbidden: use "by any automated means (unless you are an authorised Mojeek API user)", and scraping "expressly prohibited" ([terms][mojeek-terms]) |
| Bing | Forbids circumventing access restrictions, with "impermissible scraping" as an example; content is for noncommercial, personal use ([terms][ms-terms]) |
| Brave | Says scraper traffic is not traffic it wants to serve and points to its API ([post][brave-blog]). `robots.txt` disallows `/search` ([file][brave-robots]) |
| DuckDuckGo | No clause on automation in the [terms][ddg-terms] or the [use policy][ddg-aup], which do forbid disrupting the service. `duckduckgo.com/robots.txt` disallows `/html`; `html.duckduckgo.com/robots.txt` allows all paths |
| Qwant | `robots.txt` disallows `/?*q=*` ([file][qwant-robots]). Terms not found |
| Startpage, Yep | Terms not read: both sites refused the automated request |

SearXNG now answers challenges itself for `mojeek`, `startpage` and, when one appears, `duckduckgo web`. Turning these on means defeating an access control, which is outside this effort's scope. `startpage` and `mojeek` stay off as long as the settings do not say `inactive: false`. Impersonation, in contrast, applies to every engine in any image after 2026-09-04 and cannot be turned off by a setting.

### Moving to the newest image with today's settings file

- `startpage` and `mojeek` disappear. The file sets `disabled: false`, but `inactive: true` from the defaults wins ([engines/\_\_init\_\_.py L319][init]). Five engines remain.
- `brave` returns, because `disabled: false` overrides the new default. Its links would reach the crawler as `http://go/v1/…`. Remove `brave` from both lists.
- `bing` and `brave` use HTTP/3, which needs outgoing UDP port 443. If UDP is blocked, a maintainer measured a wait of about 5 seconds before the fallback ([PR #6620][c6620]), which is longer than the default timeout of 3 seconds.
- A request with `time_range` skips `bing`, `qwant` and `yep` without reporting it, in both versions ([abstract.py L268][abstract]). Thorondor sends it for `freshness`.

### Options

| Option | Gain | Cost or risk |
|---|---|---|
| **A. Send a language** (`search.default_lang`, or `language` in the client) | Removes the two failures of finding 3 without new software | Biases results to one region. For Bing, choose a region other than `us`, `cn` or `ru`. It does not fix the fingerprint, so it is not enough on the pinned image |
| **B. Upgrade the image** | Browser fingerprint; DuckDuckGo and Qwant can work again | Needs repeated upgrades. Every engine is impersonated, including those whose terms object |
| **C. Add one general API engine** (`braveapi`, `exaapi` or `keenable`) | The only path the provider permits and supports | A key and a provider that sees the queries. One request per sub-query. ADR 0103 leaves this to the operator, so making it the default changes that decision |
| **D. Add vertical engines without a key** | Permitted and stable for code, packages and science | They do not answer general questions. Most are outside the `general` category, so the client must send `categories` or `engines` |
| **E. Replace SearXNG with another front end** | None measured | Same engines, same blocks, and less maintenance activity |

Conclusion: C carries the general web and D the verticals. A and B make DuckDuckGo a best-effort extra, not a foundation. E solves nothing.

## Open questions and unknowns

- Whether this address has a poor reputation. A person can check by opening each engine in a browser on the same connection: a CAPTCHA there points to the address, no CAPTCHA points to the client.
- Whether the logged DuckDuckGo value is `wt-wt`. That would confirm finding 3 for this instance.
- Whether Bing's results were relevant. The log cannot show it. Compare the titles of stored Bing results with their queries.
- Whether the logged Yep code is 403 (missing header) or 404 (changed API).
- Whether Yep's unofficial address still works. The data from public instances conflicts.
- How Bing picks unrelated results. One maintainer reports garbage for `us` with a market parameter ([PR #6671][p6671]), a reporter measured 4 of 4 relevant ([#6944][i6944]).
- How good the results of Keenable, Mwmbl, Marginalia, Purili and ReaderFunded are for agent queries. Not measured.
- Whether `braveapi` works on the pinned image. Its request bugs were reported after the client change.
- When [PR #7035][p7035] makes Brave links usable, and whether results will carry the real address or a proxied one.
- The terms of Startpage, Qwant and Yep, and Keenable's keyless limit, which it does not publish as a number.

## Sources

Repository (this checkout, branch `dev`):

- `docker-compose.yml:165`
- `searxng/settings.yml:1-38`
- `orchestrator/clients/searxng_client.py:19-30`
- `docs/adr/0103-api-backed-engines-are-the-operators-choice.md`

SearXNG source, `9fea41204` and `3d7dbb6a3` — verified 2026-12-22:

- [client.py][client], [abstract.py][abstract], [webadapter.py][webadapter], [engines/\_\_init\_\_.py][init], [settings.yml][settings]
- [duckduckgo.py][ddg], [bing.py][bing], [brave.py at the pinned commit][braveold], [google_cse.py][cse], [semantic_scholar.py][s2]
- [Removal of the Reddit engine][reddit]
- [Default headers of httpx][httpx]

SearXNG issues and pull requests — verified 2026-12-22:

- Network layer: [PR #6620][p6620], [PR #5476][c5476], [#6833][i6833]
- DuckDuckGo: [#6596][i6596], [#6779][i6779], [#6931][i6931], [#6986][i6986], [#7028][i7028], [#7068][i7068], [PR #6946][p6946], [PR #7027][p7027], [PR #7037][p7037]
- Qwant: [#3929][i3929], [#6358][i6358], [#6885][i6885], [PR #6894][p6894]
- Startpage: [#6520][i6520], [#7034][i7034], [#7047][i7047], [PR #6669][p6669], [PR #6960][p6960]
- Brave: [#4653][i4653], [#6819][i6819], [#6967][i6967], [#6997][i6997], [PR #6836][p6836], [PR #6971][p6971], [PR #7035][p7035]
- Yep: [#6961][i6961], [PR #6845][p6845]
- Mojeek: [#4307][i4307], [#7048][i7048], [PR #6696][p6696]
- Bing: [#4964][i4964], [#6944][i6944], [PR #6671][p6671]
- Tavily: [PR #6499][p6499]

SearXNG documentation, images and statistics — verified 2026-12-22:

- [Outgoing][d-out], [search][d-search], [general][d-general], [CAPTCHA page][d-captcha], [maintenance][d-update]
- [Docker Hub][hub], [searx.space data][searxspace]

Engine and API pages — verified 2026-12-22:

- Brave: [post on cloaked links][brave-blog], [API][brave-api], [API terms][brave-terms], [robots.txt][brave-robots]
- Mojeek: [terms][mojeek-terms], [API][mojeek-api]
- Microsoft: [services agreement][ms-terms], [Bing API retirement][bing-ret]
- DuckDuckGo: [terms][ddg-terms], [acceptable use][ddg-aup]
- Qwant: [robots.txt][qwant-robots]
- Google: [Custom Search JSON API][gcse]
- General APIs: [Exa][exa], [Kagi][kagi], [Keenable][keenable], [Marginalia][marginalia], [Parallel][parallel], [Yep][yep]
- Vertical APIs: [arXiv][arxiv], [Crossref][crossref], [GitHub][gh], [OpenAlex][openalex], [Stack Exchange][se]

Alternatives and operator reports — verified 2026-12-22:

- [Whoogle][whoogle], [4get][fourget], [Degoog][degoog], [LibreY][librey], [websurfx][websurfx], [Nogon][nogon]
- [Report from a residential line][gist], [report from a home cluster][homelab]

[p6620]: https://github.com/searxng/searxng/pull/6620
[c6620]: https://github.com/searxng/searxng/pull/6620#issuecomment-5511110348
[c5476]: https://github.com/searxng/searxng/pull/5476#issuecomment-5375902439
[i6833]: https://github.com/searxng/searxng/issues/6833
[i6596]: https://github.com/searxng/searxng/issues/6596
[c6596]: https://github.com/searxng/searxng/issues/6596#issuecomment-7819864273
[i6779]: https://github.com/searxng/searxng/issues/6779
[c6779]: https://github.com/searxng/searxng/issues/6779#issuecomment-5827394344
[c6779b]: https://github.com/searxng/searxng/issues/6779#issuecomment-5815763397
[i6931]: https://github.com/searxng/searxng/issues/6931
[i6986]: https://github.com/searxng/searxng/issues/6986
[i7028]: https://github.com/searxng/searxng/issues/7028
[i7068]: https://github.com/searxng/searxng/issues/7068
[p6946]: https://github.com/searxng/searxng/pull/6946
[p7027]: https://github.com/searxng/searxng/pull/7027
[p7037]: https://github.com/searxng/searxng/pull/7037
[c7037]: https://github.com/searxng/searxng/pull/7037#issuecomment-7886652119
[i3929]: https://github.com/searxng/searxng/issues/3929
[i6358]: https://github.com/searxng/searxng/issues/6358
[i6885]: https://github.com/searxng/searxng/issues/6885
[p6894]: https://github.com/searxng/searxng/pull/6894
[i6520]: https://github.com/searxng/searxng/issues/6520
[c6520]: https://github.com/searxng/searxng/issues/6520#issuecomment-5461436405
[i7034]: https://github.com/searxng/searxng/issues/7034
[i7047]: https://github.com/searxng/searxng/issues/7047
[p6669]: https://github.com/searxng/searxng/pull/6669
[p6960]: https://github.com/searxng/searxng/pull/6960
[i4653]: https://github.com/searxng/searxng/issues/4653
[i6819]: https://github.com/searxng/searxng/issues/6819
[c6819]: https://github.com/searxng/searxng/issues/6819#issuecomment-6022635058
[i6967]: https://github.com/searxng/searxng/issues/6967
[i6997]: https://github.com/searxng/searxng/issues/6997
[p6836]: https://github.com/searxng/searxng/pull/6836
[p6971]: https://github.com/searxng/searxng/pull/6971
[p7035]: https://github.com/searxng/searxng/pull/7035
[i6961]: https://github.com/searxng/searxng/issues/6961
[p6845]: https://github.com/searxng/searxng/pull/6845
[i4307]: https://github.com/searxng/searxng/issues/4307
[c4307]: https://github.com/searxng/searxng/issues/4307#issuecomment-5575410771
[i7048]: https://github.com/searxng/searxng/issues/7048
[p6696]: https://github.com/searxng/searxng/pull/6696
[i4964]: https://github.com/searxng/searxng/issues/4964
[i6944]: https://github.com/searxng/searxng/issues/6944
[p6671]: https://github.com/searxng/searxng/pull/6671
[c6671]: https://github.com/searxng/searxng/pull/6671#issuecomment-5585422040
[p6499]: https://github.com/searxng/searxng/pull/6499
[client]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/network/client.py#L19
[abstract]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/search/processors/abstract.py
[webadapter]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/webadapter.py#L266-L267
[init]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/__init__.py#L319
[settings]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/settings.yml
[ddg]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/duckduckgo.py#L117-L127
[bing]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/bing.py#L84-L88
[braveold]: https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/searx/engines/brave.py#L215
[cse]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/google_cse.py
[s2]: https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/semantic_scholar.py#L51
[reddit]: https://github.com/searxng/searxng/commit/702f702
[httpx]: https://github.com/encode/httpx/blob/master/httpx/_client.py
[d-out]: https://docs.searxng.org/admin/settings/settings_outgoing.html
[d-search]: https://docs.searxng.org/admin/settings/settings_search.html
[d-general]: https://docs.searxng.org/admin/settings/settings_general.html
[d-captcha]: https://docs.searxng.org/admin/answer-captcha.html
[d-update]: https://docs.searxng.org/admin/update-searxng.html
[hub]: https://hub.docker.com/r/searxng/searxng/tags
[searxspace]: https://searx.space/data/instances.json
[brave-blog]: https://brave.com/blog/google-goto-anti-scraping/
[brave-api]: https://brave.com/search/api/
[brave-terms]: https://api-dashboard.search.brave.com/documentation/resources/terms-of-service
[brave-robots]: https://search.brave.com/robots.txt
[mojeek-terms]: https://www.mojeek.com/about/terms.html
[mojeek-api]: https://www.mojeek.com/services/search/web-search-api/
[ms-terms]: https://www.microsoft.com/en-us/servicesagreement
[bing-ret]: https://learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement
[ddg-terms]: https://duckduckgo.com/terms
[ddg-aup]: https://duckduckgo.com/acceptable-use
[qwant-robots]: https://www.qwant.com/robots.txt
[gcse]: https://developers.google.com/custom-search/v1/overview
[exa]: https://exa.ai/pricing
[kagi]: https://help.kagi.com/kagi/api/overview.html
[keenable]: https://docs.keenable.ai/rate-limits.md
[marginalia]: https://about.marginalia-search.com/article/api/
[parallel]: https://docs.parallel.ai/getting-started/pricing
[yep]: https://ahrefs.com/yep
[arxiv]: https://info.arxiv.org/help/api/tou.html
[crossref]: https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/
[gh]: https://docs.github.com/en/rest/search/search
[openalex]: https://help.openalex.org/api/authentication/
[se]: https://api.stackexchange.com/docs/throttle
[whoogle]: https://github.com/benbusby/whoogle-search
[fourget]: https://git.lolcat.ca/lolcat/4get
[degoog]: https://github.com/degoog-org/degoog
[dg422]: https://github.com/degoog-org/degoog/issues/422
[dg239]: https://github.com/degoog-org/degoog/issues/239
[librey]: https://github.com/Ahwxorg/LibreY
[websurfx]: https://github.com/neon-mmd/websurfx
[nogon]: https://github.com/asciimoo/nogon
[gist]: https://gist.github.com/sztlink/a58eef3c677a08c1cd16ecfc5ecec56d
[homelab]: https://github.com/Taegost/homelab-k8s/issues/66
