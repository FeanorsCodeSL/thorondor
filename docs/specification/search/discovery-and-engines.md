# Discovery and engines
[Search](README.md) · [System specification](../README.md)

How sub-queries become candidate URLs through SearXNG, which engines SearXNG queries, and how the answers are read and merged. Read this page before you change `searxng/settings.yml`, the SearXNG client or the merge.

## SearXNG

SearXNG runs as an unmodified upstream image under the AGPL-3.0 license. Thorondor configures it through files and calls it over HTTP; it holds no SearXNG code. Both release guards fail when the `searxng` service of `docker-compose.yml` has a `build:` key.

| File | Sets |
|---|---|
| `searxng/settings.yml` | The engines, the result formats, the listen address and port `8080` |
| `searxng/limiter.toml` | The proxies and address ranges for SearXNG's own limiter; `searxng/settings.yml` sets no `server.limiter` |

`thorondor_cli/assets/searxng/` holds a copy of both files for managed projects. Both release guards fail when a copy differs.

### Engines

The seven enabled engines are `bing`, `brave`, `duckduckgo`, `mojeek`, `qwant`, `startpage` and `yep`. Each appears twice in `searxng/settings.yml`: `use_default_settings.engines.keep_only` keeps its stock definition and leaves out every other engine, and `engines` enables it with `disabled: false`.

- To add a stock engine, add it to both lists.
- To add an engine that needs an API key, configure it in the same file. No code changes.
- Repeat the change in `thorondor_cli/assets/searxng/settings.yml`.

### Result format

`search.formats` lists `html` and `json`. The client asks for `format=json` and reads nothing else, so `json` must stay in the list.

## Flow

1. `_discover_results` in `orchestrator/pipeline.py` starts one attempt per [sub-query](query-planning.md), all at the same time, each limited by `DISCOVERY_TIMEOUT_S`.
2. `SearxngDiscovery` in `orchestrator/clients/searxng_client.py` sends `GET {SEARXNG_URL}/search` with `q`, `format=json`, and `time_range` when the request has `freshness`. It adds the constant header `X-Real-IP: 127.0.0.1`, the request ID, and `SEARXNG_API_KEY` as a bearer token when that variable has a value.
3. It reads each result's URL, title, snippet, score, publication date, engines and engine positions, and the list `unresponsive_engines`.
4. `stats.subquery_diagnostics` records one entry per attempt. A failed attempt does not discard the results of the others.
5. `stats.engine_contributions` counts the reported results per engine before the merge, for at most 32 engines.
6. `merge_dedup` in `orchestrator/merge.py` joins the result sets. `stats.urls_discovered` counts the merged URLs.

[Degraded modes](degraded-modes.md#discovery) states what a failed attempt or engine does to the response.

## Merge

- Two results are the same when `normalize_url` in `orchestrator/normalize.py` gives the same key. The key lower-cases the scheme and host and drops the default port, `utm_` parameters, the fragment, path parameters and trailing slashes. `www.` and the bare domain stay different.
- The merged result keeps the title, snippet, date and original URL of the copy with the highest score. A URL that several engines or sub-queries report gets no bonus; its contributions stay visible in `stats.url_diagnostics`.
- Results are ordered by score, then by key.

## Limits

- SearXNG's score is used as it is. A score that is missing, zero or negative becomes `1 / position` in the result list.
- A result without a URL is dropped. A malformed field makes the whole attempt fail with `malformed_response`; an invalid engine position becomes unknown instead.
- Each result keeps at most 16 engines and 16 positions.
- SearXNG chooses and calls the engines. Thorondor has no engine adapter and reports no latency per engine; `elapsed_ms` of an attempt covers the whole SearXNG request.
- The text of each sub-query reaches the public search engines that SearXNG queries.
- Language, category and safe search are SearXNG defaults; `searxng/settings.yml` does not set them.
- The bundled SearXNG has no authentication. `SEARXNG_API_KEY` serves an instance behind an authenticating proxy.

[Site crawl](../site-crawl/README.md) uses the same client to add URLs of one host. [URL safety](../url-safety/README.md) owns the network that SearXNG uses, and [Deployment](../deployment/README.md) the image, the mount and `SEARXNG_SECRET`.

## Decision

- [SearXNG runs unmodified behind an HTTP interface](../../adr/0100-searxng-runs-unmodified.md)
- [SearXNG serves its results as JSON](../../adr/0101-searxng-serves-json.md)
- [SearXNG queries seven engines](../../adr/0102-searxng-queries-seven-engines.md)
- [API-backed engines are the operator's choice](../../adr/0103-api-backed-engines-are-the-operators-choice.md)
- [Search engines are reached only through SearXNG](../../adr/0104-engines-are-reached-only-through-searxng.md)
- [SearXNG requests carry a loopback client address](../../adr/0106-searxng-requests-carry-a-loopback-client-address.md)
- [The SearXNG limiter passes the container address range](../../adr/0107-the-searxng-limiter-passes-the-container-range.md)
- [A missing score becomes a rank score](../../adr/0111-a-missing-score-becomes-a-rank-score.md)
- [The merge keeps the best upstream score](../../adr/0112-the-merge-keeps-the-best-upstream-score.md)
