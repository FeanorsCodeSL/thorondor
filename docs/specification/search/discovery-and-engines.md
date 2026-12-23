# Discovery and engines
[Search](README.md) · [System specification](../README.md)

How a query becomes candidate URLs through SearXNG: which sources are asked, how their requests are spaced, when a source rests, which answers are dropped, and how the results are read and merged. [Browser backup](browser-backup.md) describes the one source that is not reached through SearXNG. Read this page before you change `searxng/settings.yml`, the source schedule, the discovery stage, the SearXNG client or the merge.

## SearXNG

SearXNG runs as an unmodified upstream image under the AGPL-3.0 license. Thorondor configures it through files and calls it over HTTP; it holds no SearXNG code. Both release guards fail when the `searxng` service of `docker-compose.yml` has a `build:` key.

| File | Sets |
|---|---|
| `searxng/settings.yml` | The engines, the result formats, the language, the contact address, the listen address and port `8080` |
| `searxng/limiter.toml` | The proxies and address ranges for SearXNG's own limiter; `searxng/settings.yml` sets no `server.limiter` |

`thorondor_cli/assets/searxng/` holds a copy of both files for managed projects. Both release guards fail when a copy differs.

- `use_default_settings.engines.keep_only` lists the [sources](#sources), `keenable` and `bing`, and leaves out every other engine. An engine that is `disabled` in the stock settings stays so: SearXNG asks it when a request names it.
- `wikipedia` runs the engine `mediawiki` with `search_type: text`, a full-text search. `language_support: true` belongs to it: SearXNG does not start without that value, because it knows languages for the name `wikipedia`.
- `search.default_lang` and `ui.default_locale` are `en`. SearXNG translates the reasons of a failure, and the [refusal rule](#rests) reads them in English. A request without a language also gets [refused more often](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md).
- `search.suspended_times`, `search.ban_time_on_fail` and `search.max_ban_time_on_fail` are `0`, so only Thorondor decides how long a source rests.
- `search.formats` lists `html` and `json`. The client asks for `format=json` and reads nothing else, so `json` must stay in the list.

## Sources

A source is one SearXNG engine that Thorondor asks by name, or the browser backup. `configured_sources` in `orchestrator/source_schedule.py` builds the list of the engines:

| Group | Sources | Asked for | Pause | Allowance |
|---|---|---|---|---|
| `open`, a program interface | `DISCOVERY_OPEN_SOURCES`: `mwmbl` | Every query | 1 s | `mwmbl` 1,000 requests in 30 days, `keenable` 1,000 in an hour |
| `engine` | `DISCOVERY_ENGINES`: `duckduckgo`, `yahoo`, `seznam` | Every query: at most two, those that were asked least recently first | `DISCOVERY_ENGINE_PAUSE_S`, plus up to 4 s at random | None |
| `code` | `stackoverflow`, `github`, `mdn` | The topic `code` | 6 s | `stackoverflow` 300 requests in a day |
| `science` | `arxiv`, `wikipedia` | The topic `science` | 3 s | None |
| `backup` | `duckduckgo-browser`, the [browser backup](browser-backup.md), while `DISCOVERY_BROWSER_BACKUP_ENABLED` is `true` | Step 3 of the [flow](#flow) | 30 s | None |

- No source needs a key. `keenable` works without one and is off, because its terms are the operator's decision ([0103](../../adr/0103-api-backed-engines-are-the-operators-choice.md)). To use it, add it to `DISCOVERY_OPEN_SOURCES`.
- `bing` is off, because it answers this client with results for the first word of the question ([0141](../../adr/0141-search-asks-program-interfaces-and-three-engines.md)). To use it, add it to `DISCOVERY_ENGINES`.
- To add another engine, add it to `keep_only`, or define it under `engines` with its key, in `searxng/settings.yml` and its copy, and name it in `DISCOVERY_OPEN_SOURCES` or `DISCOVERY_ENGINES`. No code changes.
- A name in both lists belongs to the first group of the table that has it.
- The topic is the field `topic` of a [search request](../agent-interface/request-fields.md#searchrequest), `general` by default. `general` adds no source.

## Schedule

`SourceSchedule` in `orchestrator/source_schedule.py` decides which sources a request asks. A caller reserves sources before the request and releases them after it.

- A source is free when no request to its provider is open, the pause of the provider is over, the source does not rest and its allowance is not used up.
- A provider is the service behind a source. A source without a `provider` of its own is its own provider; two sources with one `provider`, `duckduckgo` and `duckduckgo-browser`, share the open request and the pause.
- The pause runs from the end of a request to the start of the next one, and has the length of the source that asked last.
- `reserve` returns every free program interface and topic source and at most two free engines, at once. When none is free, it waits for the first one that becomes free, and returns nothing when that cannot happen in time.
- With engines among its names and none of them free, `reserve` also waits while other sources are free: for the first engine, at most as long as the longest pause of an engine. It does not wait when every engine is free later than that, for example because all of them rest.
- A reservation expires after `DISCOVERY_TIMEOUT_S`, and the pause follows it. So a process that stopped during a request blocks no source for longer.
- `Reservation.waited` is `true` when `reserve` slept or retried before obtaining sources, and `false` when sources were free immediately.
- `release(reservation, failures, *, sent=True)` clears the reservation and sets the source's pause. When `sent` is `false` (an abandoned reservation returned on cancellation or a source dropped before dispatch because `/config` does not list it), `period_requests` is decremented by one within the active allowance period while preserving the pause. A dispatched request that receives no answer (`sent=True, failures=None`) retains both its allowance count and its pause.

### Rests

| Answer of a source | Effect |
|---|---|
| A reason that contains `CAPTCHA`, `too many requests`, `access denied`, `challenge` or `rate_limited` | A refusal: the source rests for the first value of `DISCOVERY_REST_S`, after a second refusal in a row for the second, and from the third on for the third |
| Such a reason of the source of the group `backup` | A refusal of every source of its provider |
| A timeout | None |
| Any other failure | The third in a row counts as one refusal of this source alone |
| No failure, with or without results | Ends both rows |
| None, because SearXNG failed or the deadline came first | None |

### State

The schedule keeps its state in the SQLite database `DISCOVERY_STATE_PATH`, one row per source: the reservation and its end, the last request, the end of the pause and of the rest, the refusals and failures in a row, and the requests of the allowance period. It holds no query and no result.

- Each change is one write transaction, so several processes on one file never ask one provider at the same time, and a restarted service continues with the same rests.
- `SourceSchedule` tracks the `(st_dev, st_ino)` identity of its initialized file and runs `CREATE TABLE IF NOT EXISTS` and `PRAGMA quick_check(1)` only when opening an uninitialized or replaced file, publishing the identity after both succeed and clearing it on error or before corruption recovery.
- A state that cannot be read is replaced by an empty one, with a warning.
- A state that cannot be written is kept in memory until the process ends, with a warning.

## Flow

`discover` in `orchestrator/discovery_stage.py` runs three steps under the one deadline `DISCOVERY_TIMEOUT_S`, and keeps every result that arrived before it:

1. The query asks its free sources. It waits while none of its sources is free, and up to one pause for an [engine](#schedule).
2. With too few URLs, the caller's query goes to the next two free engines, without those that got it in step 1 and, while the backup is not resting, without those of its provider. The step needs more than one second of remaining time.
3. With still too few, the [browser backup](browser-backup.md) is asked once with the caller's query. While it is not resting, steps 1 and 2 end 10 seconds before the deadline, or a third of `DISCOVERY_TIMEOUT_S` when that is less.

Too few means fewer than five different URLs, or fewer than `max_urls` when that is smaller, that pass the URL check, the operator's domain lists and the domains of the request.

One request of steps 1 and 2 is:

1. `SearxngDiscovery` in `orchestrator/clients/searxng_client.py` reads `GET {SEARXNG_URL}/config` and caches only successful parsed `time_range_support` maps for `SEARXNG_CONFIG_CACHE_TTL_S` seconds (`0` disables caching) using the running event loop's monotonic clock; failed or non-200 `/config` responses are not cached. Only names that `/config` lists are asked, because SearXNG asks all its general engines when it knows none of the names. With `freshness`, only sources with `time_range_support` are asked, because SearXNG skips the others without a report. A configured source that is missing is [logged](../agent-interface/logging-and-request-ids.md) once.
2. The schedule reserves the sources. When the reservation is granted immediately (`not reservation.waited`) and the cache is fresh (or caching is disabled), the redundant post-reservation `/config` request is skipped. When the reservation waited (`reservation.waited`), `known_sources(..., refresh=True)` refreshes `/config` unconditionally so an engine removed during the wait is never queried; any source missing from the refreshed list is released with `sent=False` so its allowance count is refunded.
3. `GET {SEARXNG_URL}/search` carries `q`, `format=json`, `engines` with the names, and `time_range` with `freshness`. It has the constant header `X-Real-IP: 127.0.0.1`, the request ID, and `SEARXNG_API_KEY` as a bearer token when that variable has a value. The marks `!`, `:` and `<` at the start of a word are left out of `q`, because SearXNG reads them as commands that change the engines, the language or the time limit.
4. The client reads each result's URL, title, snippet, score, publication date, engines and engine positions, and the list `unresponsive_engines`. It drops an engine that was not asked, and a result that no asked engine contributed.
5. The sources are released with the failures that SearXNG names for them.

`stats.subquery_diagnostics` records one entry per request of a step, and `stats.engine_contributions` counts the reported results per engine before the merge, for at most 32 engines. `stats.urls_discovered` counts the merged URLs. [Degraded modes](degraded-modes.md#discovery) states what a failed request or source does to the response.

[Site crawl](../site-crawl/site-map.md) uses `ask_sources`, one request of step 1, to add URLs of one host.

## Off-topic answers

An engine can answer with unrelated pages instead of refusing. The results of each source are compared with the query that it got:

- The results of a source are those that list it as a contributing engine, in its own order. The first ten count.
- The words of the query with four or more letters are searched in title, snippet and URL, without case and accents. A result matches when it has one of them.
- An answer of at least five results with fewer than two matches is off topic. A result that only off-topic sources contributed is dropped, and `stats.unresponsive_engines` names each such source with the reason `off_topic`. The source does not rest.
- Nothing is dropped when the query has no such word, or when every source that got the same text in this search is off topic. The sources of all steps count, so a later answer can show that an earlier one was off topic. Words of a script without upper and lower case do not count, because such a script can write a sentence without spaces.

An answer about a single word of the question matches, so it is not off topic.

## Merge

- Two results are the same when `normalize_url` in `orchestrator/normalize.py` gives the same key. The key lower-cases the scheme and host and drops the default port, `utm_` parameters, the fragment, path parameters and trailing slashes. `www.` and the bare domain stay different.
- The merged result keeps the title, snippet, date and original URL of the copy with the highest score. A URL that several engines or discovery steps report gets no bonus; its contributions stay visible in `stats.url_diagnostics`.
- Results are ordered by score, then by key.

## Limits

- SearXNG's score is used as it is. A score that is missing, zero or negative becomes `1 / position` in the result list.
- A result without a URL, or with one that cannot be parsed, is dropped. A malformed field makes the whole request fail with `malformed_response`; an invalid engine position becomes unknown instead.
- Each result keeps at most 16 engines and 16 positions.
- SearXNG calls the engines, except in the browser backup. Thorondor has no other engine adapter and reports no latency per engine; `elapsed_ms` of a diagnostic covers the wait for a source and the whole SearXNG request.
- The text of the query reaches the public search engines that are asked.
- Category and safe search are SearXNG defaults; `searxng/settings.yml` does not set them.
- The bundled SearXNG has no authentication. `SEARXNG_API_KEY` serves an instance behind an authenticating proxy.

[URL safety](../url-safety/README.md) owns the network that SearXNG uses, and [Deployment](../deployment/README.md) the variables, the image, the mount and `SEARXNG_SECRET`.

## Decision

- [SearXNG runs unmodified behind an HTTP interface](../../adr/0100-searxng-runs-unmodified.md)
- [SearXNG serves its results as JSON](../../adr/0101-searxng-serves-json.md)
- [API-backed engines are the operator's choice](../../adr/0103-api-backed-engines-are-the-operators-choice.md)
- [SearXNG requests carry a loopback client address](../../adr/0106-searxng-requests-carry-a-loopback-client-address.md)
- [The SearXNG limiter passes the container address range](../../adr/0107-the-searxng-limiter-passes-the-container-range.md)
- [A missing score becomes a rank score](../../adr/0111-a-missing-score-becomes-a-rank-score.md)
- [The merge keeps the best upstream score](../../adr/0112-the-merge-keeps-the-best-upstream-score.md)
- [Search asks program interfaces and three engines without a key](../../adr/0141-search-asks-program-interfaces-and-three-engines.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md)
- [Off-topic answers are dropped](../../adr/0143-off-topic-answers-are-dropped.md)
- [Engines are reached through SearXNG, and one of them also through a browser](../../adr/0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md)
- [The caller names the topic](../../adr/0145-the-caller-names-the-topic.md)
