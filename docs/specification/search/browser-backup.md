# Browser backup
[Search](README.md) · [System specification](../README.md)

How a search asks DuckDuckGo in a real browser when its other sources bring too little: when the browser is asked, which page it opens, what is read from that page, and what a failure does. Read this page before you change `orchestrator/clients/browser_discovery.py` or `DISCOVERY_BROWSER_BACKUP_ENABLED`.

The backup is the [source](discovery-and-engines.md#sources) `duckduckgo-browser`, `BROWSER_SOURCE` in `orchestrator/source_schedule.py`. Its provider is `duckduckgo`, so the two share one open request and one pause. With `DISCOVERY_BROWSER_BACKUP_ENABLED=true`, `build_deps_from_settings` in `orchestrator/pipeline_seams.py` adds the source to the schedule and passes a `BrowserDiscovery` to the discovery stage. With `false`, the source does not exist, and the other steps have the whole `DISCOVERY_TIMEOUT_S`.

## When it is asked

- Step 3 of [discovery](discovery-and-engines.md#flow) asks it once, with the caller's query, when the steps before it left too few URLs. That includes a search whose other sources all rest, and one during which SearXNG does not answer. The search of a site map never asks it.
- While it does not rest, steps 1 and 2 end early: 10 seconds before the deadline, or a third of `DISCOVERY_TIMEOUT_S` when that is less.
- While it does not rest, step 2 leaves out the engines of its provider, because the same engine would get the same question twice.
- It waits for the pause of its provider: the pause of an engine after a request to `duckduckgo`, and 30 seconds after a request of its own. When the pause ends after the deadline, it is not asked, and no entry of `stats.subquery_diagnostics` shows it.

## Flow

1. The marks that DuckDuckGo reads as a [command](../deployment/upstream-components.md#duckduckgo-result-page) are left out of the query: `!` and `\` at the start of a word, and `!` at its end. They would send the browser to another site. A query of nothing but marks opens no page and gives an empty answer.
2. The address is `https://duckduckgo.com/?ia=web&q=<query>`. `freshness` adds `df` with `d`, `w`, `m` or `y`.
3. A `Crawl4aiExtractor` opens the address with the identity of a [requested page](../page-fetch/crawl4ai-client.md#identities) and `settle_s` `2`. The backup has a client of its own with one slot beside those of `CRAWL_CONCURRENCY`, so the pages of other searches do not use up its time.
4. The HTML of the page is read with `HTMLParser`:

   | Part | Mark in the HTML |
   |---|---|
   | The area of the results | `data-testid="mainline"` |
   | A result of the web | An `li` in that area with `data-layout="organic"`. Advertisements, videos and related searches have other values |
   | Its address and title | An `a` with `data-testid="result-title-a"` |
   | Its snippet | `data-result="snippet"` |
   | A request for a proof that a person is there | `id="challenge-form"`, or a class or `data-testid` that starts with `anomaly-modal`, anywhere on the page |

5. A result stays when its address is an `http` or `https` URL that can be parsed and does not belong to `duckduckgo.com` or a subdomain. An address that the page lists twice is one result. Its score is `1 / position`.

The results then pass the URL check, the [off-topic check](discovery-and-engines.md#off-topic-answers), the merge and the selection like all others. The operator's [domain lists](../url-safety/domain-lists.md) decide about the results and not about the result page: `duckduckgo.com` in `DOMAIN_BLOCKLIST` does not turn the backup off. A final URL of the result page that differs from the requested one must pass the [address policy](../url-safety/address-policy.md).

## Failures

`BrowserDiscovery.search` returns a failure and does not raise it. `stats.unresponsive_engines` names `duckduckgo-browser` with the reason:

| Answer | Reason | Effect on the [rests](discovery-and-engines.md#rests) |
|---|---|---|
| The page asks for a proof, also with the status of a success, or Crawl4AI reports a block | `challenge` | A refusal: `duckduckgo-browser` and `duckduckgo` rest |
| DuckDuckGo answers with status `429` | `rate_limited` | As above |
| The Crawl4AI service itself answers with status `429`, so no page was opened | `capacity_unavailable` | The third failure in a row rests `duckduckgo-browser` alone |
| The page has no area of the results | `malformed_response` | As above |
| The page is not loaded in time | `upstream_timeout` | None |
| Any other [fetch outcome](../page-fetch/fetch-outcomes.md) without a page | Its code | As for `capacity_unavailable` |

- An area without a result of the web is an empty answer and no failure.
- When the deadline of discovery comes first, `stats.unresponsive_engines` has no entry. The entry of `stats.subquery_diagnostics` has the `failure_reason` `timeout`, and nothing rests.
- A refusal of the browser counts as one more refusal in a row for both sources, so the rest of each grows from its own count. An answer of the browser ends only its own row.
- A refusal of `duckduckgo` does not rest the browser.
- Thorondor answers no challenge and opens the page once.

## Limits

- The structure of the page belongs to DuckDuckGo and can change at any time. A changed page gives `malformed_response` or an empty answer. [Upstream components](../deployment/upstream-components.md#duckduckgo-result-page) says what is known about it, and that the form of a challenge comes from other projects.
- Only the results that the page shows when it opens are read. Nothing is clicked or scrolled.
- The general [challenge rule](../page-fetch/fetch-outcomes.md) applies before the page is read. A result page with less than 500 characters of visible text and a word such as `captcha` in it is a `challenge`, also when the word comes from the query.
- The query reaches DuckDuckGo from the network of Crawl4AI, and the log of Crawl4AI holds the address with it.

## Decision

- [A missing score becomes a rank score](../../adr/0111-a-missing-score-becomes-a-rank-score.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md)
- [Engines are reached through SearXNG, and one of them also through a browser](../../adr/0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md)
- [A requested page and a site crawler have two identities](../../adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
