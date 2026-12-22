# Findings of the documentation audit

## Summary

While the documentation was written, every page was compared with the code. This file lists what looked wrong in the code, the scripts and the configuration. Nothing here is fixed: the documentation describes what the system does today, and each row waits for a decision.

These are the findings a person notices first:

- **The default model servers never sort results by relevance.** With the servers that the standard deployment starts, every request to sort the results is refused, so a search returns them in a poorer order and the check at the end of the deployment fails.
- **An installation without a copy of the source does not start.** The published images it selects lack the health address that the deployment waits for, so it gives up after two minutes.
- **Removing Thorondor can delete too much.** Run on a copy of the source, the removal command deletes the stored data before it refuses. If the project folder already held other files, it deletes those too.
- **The scripts for the llama.cpp servers trip over themselves.** They download the models to the wrong folder, and the final check replaces the servers they have just started.
- **Text in languages without spaces is hardly divided.** A page in Japanese stays one large piece, which makes its passages poor.

The next step is `/triage`, which takes the rows one by one and gives each its label.

## How to read the tables

- One row is one defect. Rows are grouped by the capability that owns the location, and ordered by the effect on a person who uses the system, strongest first.
- Line numbers are those of commit `c831736`. Product code, tests, Compose files and templates are unchanged since then; the lines of the two release guards are those of this branch.
- `Evidence` starts with how the effect is known: `Executed` (it was observed with the test fakes, a stub or the command itself), `Read` (it follows from the code), or `Not run` (it depends on something that was not tried).
- `Class` is a proposal in the terms of [triage labels](../../docs/agents/triage-labels.md).
- A weakness that someone could exploit does not belong in this file. Report it as the [security policy](../../SECURITY.md#reporting-a-vulnerability) says.

## Search

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| search-1 | `orchestrator/clients/chunker_client.py:173-176`, `orchestrator/clients/chunker_client.py:136-142`, `orchestrator/markdown_cleaner.py:62-64` | A page that the chunking service refuses with a 4xx status leaves a search without a statistic or a log line. A page whose Markdown is only whitespace is refused this way; when it is the only page, the search fails as `chunker_unavailable` instead of ending empty | Executed | bug |
| search-2 | `orchestrator/pipeline.py:369-372` | With `ALLOWLIST_ONLY=true`, `domains` and `DOMAIN_ALLOWLIST` are compared as raw text, while selection matches canonical hosts and subdomains. `docs.example.com` or `EXAMPLE.com` under the operator entry `example.com` ends with `no_urls_after_selection` | Executed with `fakes.deps(domain_allowlist={"example.com"}, allowlist_only=True)` | bug |
| search-3 | `orchestrator/pipeline.py:709`, `orchestrator/pipeline.py:740-750` | `RERANKER_TIMEOUT_S` limits each request and also the whole stage, while the batches run one after another. When a later batch is slow, the scores of the finished batches are lost, and `stats.reranker_batches` is `0` | Executed with two batches | bug |
| search-4 | `orchestrator/clients/planner.py:58-67`, `orchestrator/pipeline.py:233-245` | A planner that fails looks the same in the response as one that returned the query. A JSON answer in a Markdown code fence, which chat models often give, also counts as a failure, so a configured planner can have no effect without a sign | Executed: a fenced array gives the query | bug |
| search-5 | `orchestrator/selection.py:35`, `orchestrator/prefilter.py:10` | Only `a` to `z` and `0` to `9` form a term. For a query in a non-Latin script the lexical score is `0`, and the pre-filter keeps the first chunks of each page whatever they say | Read | design |
| search-6 | `orchestrator/clients/reranker_client.py:92`, `orchestrator/pipeline.py:774` | A chunk without a score gets the lowest score minus `1.0`. With a reranker that scores from `0` to `1` and the floor `0.0`, the relevance floor drops all of them, so filling them changes only `stats.reranker_floor_filled` | Executed: two of four chunks filled, both dropped | design |
| search-7 | `orchestrator/pipeline.py:389-396` | An exception in the URL-safety filter drops every candidate without a log line, and the search ends with `no_urls_after_selection`, as if the domain lists had excluded everything | Executed | bug |
| search-8 | `orchestrator/assembly.py:61-69`, `orchestrator/pipeline.py:1043-1060`, `orchestrator/settings.py:372` | `passages` can be empty with `stats.reason` `null`: when no chunk fits and `token_count` differs from the count of words, or when `DEFAULT_TOKEN_BUDGET` is `0` or less, which nothing checks at startup | Executed for the first case, read for the second | bug |
| search-9 | `orchestrator/clients/planner.py:9`, `orchestrator/clients/planner.py:64`, `orchestrator/settings.py:207` | `MAX_SUBQUERIES` accepts `4` to `8`, and the planner never returns more than three sub-queries | Executed: an answer with four items gives three | bug |
| search-10 | `orchestrator/pipeline.py:923-926` | A URL that the URL-safety filter drops has no entry in `stats.url_diagnostics` and is not counted in `stats.url_diagnostics_omitted` | Executed | bug |
| search-11 | `searxng/limiter.toml:1-23`, `searxng/settings.yml:17-19` | The rate limits of the limiter file do nothing: `server.limiter` is not set, its default at the pinned commit is `false`, and the limiter needs a Valkey server that no stack starts | Read, in the source of the pinned SearXNG commit | design |
| search-12 | `orchestrator/evidence_metadata.py:404`, `orchestrator/evidence_metadata.py:413` | The parameter `sitemap_lastmod` and the source `sitemap` have no caller outside the tests | Read | free |
| search-13 | `orchestrator/pipeline.py:946`, `orchestrator/pipeline.py:949`, `orchestrator/pipeline.py:977` | No behavior test reaches the reasons `no_chunks_after_dedup` and `no_evidence_after_output_budget`; the tests only check that the codes exist | Read: `git grep` over `orchestrator/tests/` | free |

## Page fetch

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| page-fetch-1 | `orchestrator/clients/crawl4ai_client.py:354`, `.env.example:37`, `.env.example:115` | With the values of the template (one slot per host, 0.05 seconds of wait), two URLs of one host in one fetch give `capacity_unavailable` for the second unless the first ends within 0.05 seconds | Executed with a page that takes 0.5 seconds | bug |
| page-fetch-2 | `orchestrator/clients/crawl4ai_client.py:35`, `orchestrator/clients/crawl4ai_client.py:487` | A page that only mentions `captcha` or `just a moment` in its first 16,384 characters is a `challenge`, and its text is lost | Executed | bug |
| page-fetch-3 | `orchestrator/clients/crawl4ai_client.py:382`, `orchestrator/fetch_pipeline.py:606` | A `404` or `410` from the Crawl4AI API itself, for example with a wrong `CRAWL4AI_URL`, is stored as the removal of the page. With the cache on, a refresh replaces the stored page and reports `change.state` `removed` | Executed | bug |
| page-fetch-4 | `orchestrator/fetch_pipeline.py:990`, `orchestrator/fetch_pipeline.py:880` | An SQLite error while the cache is read or written, such as a full disk, fails the whole fetch instead of bypassing the cache | Read | bug |
| page-fetch-5 | `orchestrator/fetch_pipeline.py:791`, `orchestrator/fetch_pipeline.py:701` | Two requests with the same watch share one history. When both refresh at once, only the first can report `condition_met` `true`; the second reads the new state as its baseline | Read | design |
| page-fetch-6 | `orchestrator/fetch_pipeline.py:264` | The evidence check of a schema extraction accepts a value that is part of a longer word or number: `5` passes for an excerpt with `50` | Executed | bug |
| page-fetch-7 | `orchestrator/structured_extraction.py:484` | JSON-LD nodes after the first 16 of a list or of `@graph` are dropped with `status` `ok` and `omitted_items` `0` | Executed: 20 products give 16 documents | bug |
| page-fetch-8 | `orchestrator/clients/crawl4ai_client.py:248`, `orchestrator/fetch_pipeline.py:986` | The Crawl4AI request ignores `capabilities`. Without `javascript` the page is still rendered in the browser, while the page cache files it under the variant `http` | Read | design |
| page-fetch-9 | `orchestrator/clients/crawl4ai_client.py:274` | The argument `include_raw_html` of `fetch` has no effect: it adds `raw_html` to a set that only the content-type check reads. The raw HTML is always read and always counts toward `MAX_CONTENT_BYTES` | Read | bug |
| page-fetch-10 | `orchestrator/clients/crawl4ai_client.py:500` | `robots_refused` depends on a field `robots_denied` in the Crawl4AI answer, which no upstream contract fixture has. If the pinned version reports a refusal in another way, it surfaces as `upstream_failure`, which is retryable | Read; the upstream behavior was not checked | needs-info |
| page-fetch-11 | `orchestrator/robots_policy.py:159` | When no crawl slot was free for the robots file, the site counts as unreachable for 60 seconds, and its pages bypass the cache with the reason `robots_policy` | Read | bug |
| page-fetch-12 | `orchestrator/clients/crawl4ai_client.py:597`, `orchestrator/clients/crawl4ai_client.py:688` | The branch that prefers the original HTML of an XML page needs the content type, and the production call does not pass it. Only `_page_from_item`, which tests alone use, does | Read | bug |
| page-fetch-13 | `orchestrator/models.py:760-761` | A URL that is refused before the fetch reports the default `cache.reason`, `disabled`, although the cache is on | Executed | bug |
| page-fetch-14 | `orchestrator/page_cache.py:414`, `orchestrator/page_cache.py:424` | `clear-url`, `cleanup` and retention delete rows without `secure_delete` or `VACUUM`. The page text stays in the free space of the file until SQLite reuses it | Executed: the text is found in the file after `clear_url` | design |
| page-fetch-15 | `orchestrator/page_cache.py:210` | A database that is set aside as corrupt keeps its page text with no retention, and nothing reports or deletes it | Read | design |
| page-fetch-16 | `orchestrator/page_cache.py:555` | Every maintenance command creates a missing database, so `stats` on a wrong path reports zero pages. `cleanup` reports `0` for the pages that opening the database deleted | Executed | bug |
| page-fetch-17 | `orchestrator/page_cache.py:265` | `with self._connect()` commits and does not close the connection; closing depends on garbage collection. Only `_initialize` closes it | Read | free |
| page-fetch-18 | `orchestrator/fetch_pipeline.py:50`, `orchestrator/pipeline.py:90` | `RETRYABLE_FETCH_OUTCOMES` exists twice. The two sets are equal, and no test compares them, so `retryable` can come to differ between search and fetch | Read; compared by a script | free |
| page-fetch-19 | `orchestrator/clients/crawl4ai_client.py:716`, `orchestrator/clients/crawl4ai_client.py:723`, `orchestrator/fetch_pipeline.py:733`, `orchestrator/fetch_pipeline.py:795` | `_page_from_payload` and `_page_from_item` are used only by tests. Conditional revalidation and `not_modified` run only with an extractor that has `revalidate`; `Crawl4aiExtractor` has none | Read | design |
| page-fetch-20 | `orchestrator/page_cache.py:546` | No test runs the maintenance command; the tests call the repository methods | Read | free |

## Site crawl

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| site-crawl-1 | `orchestrator/crawl_jobs.py:552-554`, `orchestrator/crawl_jobs.py:490-496` | With the values of the template a job fails with `capacity_unavailable` about 3 seconds after its start when other crawls hold every slot for that time, because a missing slot counts as an attempt and three attempts wait 1 and 2 seconds | Executed: `failed` after 3.1 seconds | bug |
| site-crawl-2 | `orchestrator/crawl_policy.py:97` | A relative link on a page other than the seed is resolved against the seed's URL, so it can name a wrong page | Executed with a relative `href`; whether Crawl4AI returns relative links was not checked | bug |
| site-crawl-3 | `orchestrator/crawl_policy.py:160-163` | A path whose last segment holds a dot, such as `/docs/v1.2`, is refused as `unsupported_file_type`, because `.2` is compared with the allowed extensions | Executed | bug |
| site-crawl-4 | `orchestrator/politeness.py:80`, `orchestrator/robots_policy.py:266` | A `Crawl-delay` is honored up to 86,400 seconds, inside the route deadline. A site that asks for 10 seconds uses up the default map deadline of 90 seconds after about nine requests, and the map returns an error and no URLs | Read | design |
| site-crawl-5 | `orchestrator/site_pipeline.py:378` | With `query_parameters` `strip`, sitemaps that differ only in their query, such as `sitemap.xml?page=1` and `?page=2`, become one URL, which is requested without its query | Executed | bug |
| site-crawl-6 | `orchestrator/site_pipeline.py:598-605` | A seed that `include_paths` does not match, or whose extension is not in `allowed_file_extensions`, such as `/index.php`, is fetched and then ends the operation as `no_admitted_urls`. No warning says why; only the URL record does | Executed | design |
| site-crawl-7 | `orchestrator/site_pipeline.py:671-678`, `orchestrator/crawl_policy.py:350` | A page that redirects to a page already known makes the outcome `partial`, and the job `partial`, although every page was read and `pages_failed` is 0. Its record is marked `failed` with `duplicate_final_url` | Executed | bug |
| site-crawl-8 | `orchestrator/crawl_jobs.py:291-294`, `orchestrator/crawl_jobs.py:622-623` | A cancellation that arrives between the claim of a job and the registration of its event does not stop the crawl. The crawl runs to its end, and the job then becomes `cancelled` | Read | bug |
| site-crawl-9 | `orchestrator/crawl_job_store.py:726-738` | A job cancelled just before it finishes gets the state `cancelled` with the outcome of the finished crawl, for example `completed` | Read | bug |
| site-crawl-10 | `orchestrator/crawl_job_store.py:481-487` | A second process on the same job database puts the running jobs of the first back in the queue, without a warning | Read | design |
| site-crawl-11 | `orchestrator/crawl_jobs.py:393-404`, `orchestrator/pipeline.py:1208` | After a storage failure the worker first waits 60 seconds and then 30 seconds each time, the reverse of a growing wait. New jobs are refused meanwhile | Read | bug |
| site-crawl-12 | `orchestrator/sitemap_policy.py:64`, `orchestrator/sitemap_policy.py:81-86` | A sitemap inside damaged HTML is rejected as `malformed_xml` when a character whose lower-case form is longer, such as `ß`, stands before it, because positions in the case-folded text are used on the original text | Executed | bug |
| site-crawl-13 | `orchestrator/crawl_job_store.py:143-151` | A job database that was set aside keeps its page results until the operator deletes the file, whatever the retention is | Read | design |
| site-crawl-14 | `orchestrator/site_pipeline.py:588`, `orchestrator/site_pipeline.py:597` | With `CRAWL_RESPECT_ROBOTS_TXT=false` the seed page is requested before any robots rule is applied to it, because the final URL of the seed sets the origin | Executed: the seed is requested first, and the outcome is `robots_refused` | design |
| site-crawl-15 | `orchestrator/crawl_jobs.py:278` | `CRAWL_SYNC_MAX_PAGES` limits nothing. It is only reported when a job is created | Read | design |
| site-crawl-16 | `orchestrator/robots_policy.py:146`, `orchestrator/robots_policy.py:160-161` | The reuse of an earlier snapshot after a failed robots request never happens in production. Only tests pass `cached` (`orchestrator/tests/test_robots_policy.py:141`, `orchestrator/tests/test_robots_policy.py:167`) | Read | design |
| site-crawl-17 | `orchestrator/models.py:801`, `orchestrator/models.py:811` | The wire values `cancelled` and `unsafe_target` are declared as outcomes of a map or crawl and never returned | Read | free |
| site-crawl-18 | `orchestrator/politeness.py:105` | `cooldown_failures` is used only by a test | Read | free |

## Chunking

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| chunking-1 | `semantic-chunking-service/chunking/app.py:42-45` | A text in a script without spaces is barely chunked: a paragraph counts as one token, so a typical page becomes one `cluster-semantic-single` chunk with a very small `token_count` and no embedding request | Executed: 30 Japanese paragraphs, 6,658 characters, returned one chunk of 30 tokens | design |
| chunking-2 | `.env.example:32`, `.env.example:94`, `semantic-chunking-service/chunking/embedding_function.py:164`, `orchestrator/clients/chunker_client.py:132` | With the values of the template a batch may take 60 seconds and the chunk stage of a search 45, so an embedding server that hangs gives a failed search instead of chunks grouped by size | Read | bug |
| chunking-3 | `semantic-chunking-service/chunking/settings.py:49`, `semantic-chunking-service/chunking/app.py:55-60`, `semantic-chunking-service/chunking/strategies.py:27-29` | A `CHUNKER_DEFAULT_STRATEGY_VERSION` that is not registered is accepted at startup. `/health` is `ok` while every request of the orchestrator returns `400` | Read | bug |
| chunking-4 | `semantic-chunking-service/chunking/cluster_semantic.py:431`, `semantic-chunking-service/chunking/cluster_semantic.py:769` | An embedding server that returns vectors of different lengths gives `500`, and the search fails, instead of chunks grouped by size | Executed with a stub transport on both paths | bug |
| chunking-5 | `semantic-chunking-service/chunking/embedding_function.py:27-34` | An embedding endpoint that needs a query parameter cannot be configured: the query string is dropped without a message | Executed: `https://h/custom/embeddings?key=1` becomes `https://h/custom/embeddings` | bug |
| chunking-6 | `semantic-chunking-service/chunking/cluster_semantic.py:510-516` | When no split satisfies the limits, the chunks are grouped by size but keep `chunk_strategy` `cluster-semantic-dp` and `embedding_degraded` `false`, so a caller cannot see it | Executed with `max_chunk_tokens` 45, `min_chunk_tokens` 45 and `initial_segment_tokens` 41 | bug |
| chunking-7 | `semantic-chunking-service/chunking/recursive_splitter.py:27-37` | Words separated only by tabs are cut between characters, inside words too, and the parts are counted as words | Executed at segment size 5: `alpha\tbravo\tcharlie…` gives `charl` and `ie\tdel` | bug |
| chunking-8 | `scripts/gen_cluster_semantic_golden.py:17`, `semantic-chunking-service/chunking/settings.py:60`, `semantic-chunking-service/chunking/settings.py:63` | The script that regenerates the golden files fails with `RuntimeError` unless `CHUNKER_MAX_SEGMENTS_DP` and `REWARD_CACHE_MAX_SIZE` are set, and nothing in the repository sets them for it | Executed without and with the variables; with them it reproduces both golden files byte for byte | bug |
| chunking-9 | `semantic-chunking-service/chunking/app.py:59-60` | The `400` for an unknown strategy version has a `detail` wrapped in a second pair of quotes, because `str()` of a `KeyError` is its representation | Executed: `{"detail":"\"Unknown strategy_version: 'nope@9'\""}` | free |
| chunking-10 | `semantic-chunking-service/chunking/cluster_semantic.py:499-502` | The reward cache never returns a stored value, because `_fill_dp_table` asks for each group once. The cache costs memory and saves nothing | Executed on 400 random texts: `hits=0` in every `Cleared reward_cache` line | design |
| chunking-11 | `semantic-chunking-service/chunking/embedding_function.py:89-102`, `semantic-chunking-service/chunking/embedding_function.py:194-247`, `semantic-chunking-service/chunking/base.py:46-52` | `model`, `host`, `set_progress_callback`, `_embed_with_batching`, `embed_single` and `BaseChunker` have no caller in the service, the scripts or the tests | Read | free |
| chunking-12 | `semantic-chunking-service/chunking/cluster_semantic.py:375-381` | No test covers the fallback for a wrong number of vectors | Read; the path itself was executed and works | free |

## URL safety

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| url-safety-1 | `ssrf-proxy/proxy.py:321-333` | After the first plain HTTP request, every later byte of a keep-alive connection goes to the same target, so a second request for another host gets the wrong answer | Read | bug |
| url-safety-2 | `ssrf-proxy/proxy.py:274` | A client that closes its sending side early can get a truncated answer, because the proxy closes the other connection completely | Read | bug |
| url-safety-3 | `ssrf-proxy/proxy.py:236` | A `Host` header with an IPv6 address closes the connection instead of answering, because the header is split at its first colon | Read | bug |
| url-safety-4 | The service `egress-proxy` of `docker-compose.yml` and `thorondor-egress-proxy` of `docker-compose.production.yml` | The service has no health check, so Compose cannot report a proxy that stopped answering | Read, in the rendered configuration | design |
| url-safety-5 | `orchestrator/url_safety.py:38` | `filter_safe_discovery_results` is used only by `orchestrator/tests/test_pipeline.py`; the service uses the asynchronous version, so those tests do not exercise the function that runs | Read | free |
| url-safety-6 | `orchestrator/url_identity.py:158`, `orchestrator/url_identity.py:171`, `orchestrator/url_identity.py:235` | `build_url_identity`, `build_cache_identity` and `build_evidence_identity`, with `UrlIdentity`, `CacheIdentity` and `EvidenceIdentity`, are used by tests only, so these contracts have no caller in the service | Read | free |
| url-safety-7 | `parse_connect_target`, `parse_http_target`, `read_headers`, `relay` and `handle_client` in `ssrf-proxy/proxy.py` | No test covers these functions; `orchestrator/tests/test_ssrf_proxy.py` calls `safe_connect_ip` and `load_settings` only | Read | free |

Whether to fix the rows on `ssrf-proxy/` depends on [the removal of the proxy](../retained-proxy-removal/investigation.md).

## Agent interface

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| agent-interface-1 | `orchestrator/clients/searxng_client.py:176-179`, `orchestrator/observability.py:101-112` | At `LOG_LEVEL=INFO` the `httpx` logger writes the URL of each SearXNG request, so the query text is in the log beside the event that hashes it | Executed | bug |
| agent-interface-2 | `thorondor_cli/mcp_proxy.py:141-146`, `thorondor_cli/mcp_proxy.py:189-194`, `thorondor_cli/mcp_proxy.py:227-232`, `thorondor_cli/mcp_proxy.py:271-276` | The timeouts of the stdio proxy are constants, so a longer route deadline in the orchestrator does not reach a stdio client | Read | bug |
| agent-interface-3 | `orchestrator/mcp_server.py:120-158` | A tool argument of the wrong type gives a text error of the SDK without `structuredContent`, while a value outside a limit gives `invalid_request` with it. A client sees two shapes for a bad argument | Executed | design |
| agent-interface-4 | `orchestrator/mcp_server.py:349-355` | The in-process stdio server starts the crawl-job store and worker when `CRAWL_JOBS_ENABLED` is `true`, as a second process on the job database, and nothing stops it. The documentation supports it only with jobs disabled | Read | design |
| agent-interface-5 | `orchestrator/app.py:66` | The OpenAPI document reports version `0.1.0`, the default of FastAPI, while MCP reports `THORONDOR_VERSION`, `0.0.0` (`thorondor_contracts.py:5`) | Executed | bug |
| agent-interface-6 | `orchestrator/app.py:66` | `/docs`, `/redoc` and `/openapi.json` are the defaults of FastAPI. No test says that they are wanted | Read; the routes were listed from the application | design |
| agent-interface-7 | `orchestrator/app.py:194-199`, `orchestrator/app.py:237-240` | The OpenAPI document does not declare the status `499`. No caller receives it, because the connection is closed | Executed | free |
| agent-interface-8 | `orchestrator/models.py:308`, `orchestrator/models.py:965` | `SearchStats.fetch_outcome_counts` allows 16 entries and `SiteStats.fetch_outcomes` 17, while there are 17 fetch outcome codes. A search reads at most 20 pages, so 17 different codes in one search are only a theoretical case | Read | free |
| agent-interface-9 | `orchestrator/outcome_codes.py:25`, `orchestrator/outcome_codes.py:42`, `orchestrator/outcome_codes.py:58`, `orchestrator/models.py:813` | `MapOutcomeCode`, `CrawlOutcomeCode` and `CacheOutcomeCode` are used only by a test. `MapOutcomeCode` has no `no_admitted_urls`, which the response type of a map allows, so the enum and the wire type differ | Read | free |
| agent-interface-10 | `scripts/run-mcp-conformance.py:15`, `scripts/run-mcp-conformance.py:88`, `scripts/run-mcp-conformance.py:131` | The runner starts `node_modules/.bin/conformance`. On Windows that name is a shell script beside a `.cmd` file, so the start may fail with an uncaught `OSError` | Not run | needs-info |
| agent-interface-11 | `orchestrator/mcp_conformance_profile.py:184-190`, `orchestrator/mcp_conformance_profile.py:500` | An informational conformance check that fails does not block a clean run, while one with an unexplained warning does | Read | design |
| agent-interface-12 | `scripts/run-mcp-conformance.py:165-172`, `orchestrator/mcp_conformance_profile.py:470` | A conformance run with `--scenario` writes the claim of the full profile; only `expected_scenarios` shows the smaller scope | Read | bug |
| agent-interface-13 | `scripts/evaluate-mcp-conformance.py:60-66` | A malformed `checks.json` raises an uncaught `ValueError`, and the runner then stores a traceback in `evaluation.json` instead of JSON. The exit code is still not zero | Read | free |
| agent-interface-14 | `orchestrator/mcp_conformance_profile.py:490-498` | A fixture-dependent check with the status `INFO` or `SKIPPED` is listed twice in the evaluation. Only the report is affected | Read | free |
| agent-interface-15 | `scripts/mcp-conformance-server.py:31-34` | `fetch_cancelled` of the test server also becomes `true` after a normal release. No test depends on it | Read | free |
| agent-interface-16 | `orchestrator/outcome_codes.py:1` | The docstring says "future web-intelligence stages" about codes in use | Read | free |

## Configurator

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| configurator-1 | `thorondor_cli/project.py:87-91`, `thorondor_cli/project.py:114` | With `THORONDOR_HOME` set to a folder that holds other files, the command adds its files and its marker there, and `uninstall` later deletes the whole folder, the other files included | Executed: `thorondor doctor` wrote the marker beside an existing file. The deletion is read from `shutil.rmtree(root)` | bug |
| configurator-2 | `thorondor_cli/app.py:223-226`, `docker-compose.yml:1`, `thorondor_cli/assets/docker-compose.yml:1` | `uninstall` runs `down --volumes` before it checks the managed marker, so on a checkout it deletes the volumes and then refuses. Both Compose files name the project `thorondor`, so removing one also targets the other | Read | bug |
| configurator-3 | `thorondor_cli/envfile.py:119-128` | A value with `$` is written as it is, and Docker Compose expands it, so an API key `ab$cd` reaches the container as `ab` | Executed: `docker compose config` of a managed project | bug |
| configurator-4 | `thorondor_cli/envfile.py:73` | A double-quoted value with a character outside ASCII changes each time it is read, and a save writes the changed value back | Executed: `Fëanor bot` came back as `FÃ«anor bot` after one read and changed again after the next save | bug |
| configurator-5 | `thorondor_cli/state.py:127-134`, `thorondor_cli/tui/screens/model_mode.py:136-153` | Choosing `BYO endpoints` in a new project saves the bundled endpoints again, and the mode stays `bundled-models` | Executed with Textual's test driver | bug |
| configurator-6 | `thorondor_cli/harness/codex.py:40-44` | The replacement of the Codex entry stops at the next line that starts with `[`, so an existing `[mcp_servers.thorondor.env]` table stays beside the new inline `env` and the TOML becomes invalid | Read | bug |
| configurator-7 | `thorondor_cli/tui/screens/harness.py:48-67`, `thorondor_cli/tui/screens/harness.py:79-88` | Wired clients start checked and the delivery starts at `stdio`, so `Apply` turns an HTTP entry into a `stdio` one and drops variables added by hand. Clearing a check mark removes no entry | Executed with Textual's test driver for the opening state; the rest is read | bug |
| configurator-8 | `thorondor_cli/harness/common.py:15-16` | The written address is always `http://localhost:8080`; after a change of `ORCHESTRATOR_PORT` the entry names the wrong port | Read | bug |
| configurator-9 | `thorondor_cli/state.py:132-134` | A project with the embedding endpoint of the stack and an external reranker, or the reverse, is `byo`: no profile is active, the model container it needs does not start, and no check reports it | Executed: `compose_args` held neither a profile nor the overlay | bug |
| configurator-10 | `thorondor_cli/state.py:130-131`, `thorondor_cli/assets/docker-compose.llamacpp.yml:6` | In mode `llamacpp`, another reranker address entered in `Endpoints` is saved and shown on the dashboard, but the Compose file sets `http://reranker:8080`, so the container ignores it | Executed: `docker compose config` with another `RERANKER_ENDPOINT` | bug |
| configurator-11 | `thorondor_cli/tui/screens/deploy.py:49-62`, `thorondor_cli/deploy.py:69-75`, `thorondor_cli/deploy.py:122-129` | The deployment runs inside the button handler: the interface freezes and the log appears at the end. Only `DeployError` is caught, so a missing `docker` program or an HTTP error of the search escapes the handler | Read | bug |
| configurator-12 | `thorondor_cli/tui/screens/endpoint_form.py:79-95`, `thorondor_cli/probe.py:46-51` | `Test connection` also runs inside its handler, so the interface freezes for up to 30 seconds per server | Read | bug |
| configurator-13 | `thorondor_cli/tui/screens/model_mode.py:95-96`, `thorondor_cli/tui/screens/model_mode.py:249-252` | The screen tells the person to press `Apply` to fetch missing model files, but `Apply` saves `byo` and downloads nothing | Read | bug |
| configurator-14 | `thorondor_cli/tui/screens/model_mode.py:121-128`, `thorondor_cli/tui/screens/model_mode.py:163-167`, `thorondor_cli/models.py:148-149` | With a model path in a subfolder whose file is missing, `llamacpp (GGUF)` calls itself until Python stops it and shows `Cannot read llamacpp template: maximum recursion depth exceeded` | Executed with Textual's test driver | bug |
| configurator-15 | `thorondor_cli/probe.py:80`, `semantic-chunking-service/chunking/embedding_function.py:41-45` | The connection test appends `/v1/embeddings` to every address, so an address that ends in `/v1` fails the test although the chunking service accepts it | Read | bug |
| configurator-16 | `thorondor_cli/state.py:272-273`, `thorondor_cli/state.py:311` | A `localhost` address of the chat model is not rewritten, so inside the container it points at the container | Executed: a save with three `localhost` endpoints rewrote two | bug |
| configurator-17 | `thorondor_cli/assets/docker-compose.yml:29-128`, `docker-compose.yml:133-134` | The orchestrator of a managed project does not receive `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`, which the base file passes. Values in `.env` have no effect there, and the defaults of the code apply | Read, in the rendered configuration of both files | bug |
| configurator-18 | `thorondor_cli/tui/screens/model_mode.py:163-167`, `thorondor_cli/state.py:378`, `thorondor_cli/models.py:58` | The buttons verify no checksum when both model files exist, so the mode is saved with a wrong file. An empty file counts as present for a save and as missing for a download | Read | bug |
| configurator-19 | `thorondor_cli/state.py:19-52` | The type checks omit the `SITE_*`, `ROBOTS_CACHE_TTL_S`, `MAX_ROBOTS_BYTES` and `MAX_SITEMAP_*` keys that the `Search/crawl` screen edits | Executed: a save of `MAX_SITEMAP_BYTES=abc` raised no issue | bug |
| configurator-20 | `thorondor_cli/harness/__init__.py:22-28` | A client counts as wired when its file contains the text `thorondor` anywhere, a project path included | Read | bug |
| configurator-21 | `scripts/install.ps1:15-21` | The last line of the installer shows a tab and "horondor", because a backtick followed by `t` is a tab in an expandable here-string | Read | bug |
| configurator-22 | `thorondor_cli/envfile.py:165-169` | A save removes every comment of the environment file | Read | design |
| configurator-23 | `thorondor_cli/tui/screens/model_mode.py:104-107`, `thorondor_cli/models.py:107-115` | `Cancel download` marks the worker as cancelled, but the download loop does not check for it, so the transfer may go on | Not run | needs-info |
| configurator-24 | `thorondor_cli/app.py:199-204` | `uninstall` passes no profile to `down`, so the model containers of an active profile may survive | Not run | needs-info |
| configurator-25 | `thorondor_cli/harness/opencode.py:26-27`, `thorondor_cli/harness/codex.py:18` | HTTP delivery writes `type` `http` for OpenCode and Codex; whether both clients accept it is not verified | Not run | needs-info |
| configurator-26 | `thorondor_cli/tests/test_app_cli.py:96-97` | The test opens the default project, so the suite creates `~/.thorondor` in the home folder of the person who runs it, unless `THORONDOR_HOME` is set | Executed with `THORONDOR_HOME` set to an empty folder | bug |
| configurator-27 | `thorondor_cli/catalog.py:23`, `thorondor_cli/probe.py:54`, `thorondor_cli/probe.py:94`, `thorondor_cli/harness/claude_code.py:10` | Only tests call `list_models` and `probe_llm`; nothing calls the catalog or the `workspace` scope | Read | free |
| configurator-28 | `thorondor_cli/probe.py:99-112`, `thorondor_cli/state.py:149-161` | `rewrite_host_for_docker` exists twice with the same body. `test_host_rewrite_preserves_scheme_port_path_query` covers the copy that only the preview of the form uses | Read | free |

### Actions without a test

A person can do each of these, and no test proves it, so no [user story](../../docs/specification/stories.md) describes it. A story needs its test first.

| Action | Source | What the tests cover instead |
|---|---|---|
| Check a project with `thorondor doctor` | `thorondor_cli/app.py:60` | `compute_issues`, through `test_load_draft_tolerates_missing_partial_and_malformed_env` |
| Choose `BYO endpoints`, or press `Apply`, on the `Mode` screen | `thorondor_cli/tui/screens/model_mode.py:84-96` | `persist_env_changes` with mode `byo` |
| Cancel a running download | `thorondor_cli/tui/screens/model_mode.py:104` | None |
| Save the `Endpoints` form | `thorondor_cli/tui/screens/endpoint_form.py:97` | `persist_env_changes`, and leaving the form with `Esc` |
| Press `Test connection` | `thorondor_cli/tui/screens/endpoint_form.py:79` | `probe_embedding` and `probe_reranker` |
| Save the `Search/crawl` form | `thorondor_cli/tui/screens/search_settings.py:83` | Opening the screen |
| Read the issues and the Compose command on the `Validate` screen | `thorondor_cli/tui/screens/validate.py:55` | Opening the screen, and `compose_args` |
| Follow the progress, or read a failure, on the `Deploy` screen | `thorondor_cli/tui/screens/deploy.py:49` | Opening the screen, and `deploy` |
| Run an install script | `scripts/install.sh:12`, `scripts/install.ps1:13` | The text of both scripts |
| Remove the command with `thorondor uninstall` | `thorondor_cli/app.py:234-249` | `uninstall(keep_tool=True)` |

These parts of actions that have a story are not covered either:

| Part | Source | What the tests cover instead |
|---|---|---|
| Press the button `bundled-models (TEI)` | `thorondor_cli/tui/screens/model_mode.py:84` | The save method behind it |
| Type `--keep-tool` on the command line | `thorondor_cli/app.py:279` | `uninstall(keep_tool=True)` |
| Discard typed text with `Esc` | `thorondor_cli/tui/screens/endpoint_form.py:76` | `Esc` without typed text |
| Connect OpenCode from the screen, or over HTTP | `thorondor_cli/tui/screens/harness.py:87-88` | `wire_opencode` with `stdio` |
| Find the `.bak` copy of a changed client file | `thorondor_cli/harness/common.py:31-36` | None |
| A deployment that fails because the search was not reranked or exceeded the budget | `thorondor_cli/deploy.py:136-139` | The failure without passages |

## Deployment

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| deployment-1 | `orchestrator/clients/reranker_client.py:65`, `orchestrator/clients/reranker_client.py:127`, `docker-compose.yml:217-222`, `thorondor_cli/probe.py:89` | The profile `bundled-models` never reranks: the client sends `documents` and reads an object, while the pinned Text Embeddings Inference server requires `texts` and answers with a list. Every search returns `stats.reranked=false`, and the smoke check of the default deploy profile fails. The dashboard's connection test sends the same body | Read, in `router/src/http/types.rs` of the pinned commit `4150561d42c495fe95f2aebb57fbb602c13ff4e6`: `RerankRequest` has no alias for `texts`, and `RerankResponse` is a list | bug |
| deployment-2 | `.env.example:93`, `docker-compose.yml:210-215` | With `bundled-models`, a text of more than 32 segments is chunked by the fallback: the chunking service sends up to 64 texts per request and the server accepts 32 | Read: `--max-client-batch-size` defaults to 32 in `router/src/main.rs` of the pinned commit, no Compose file sets it, and `/v1/embeddings` refuses a larger batch in `router/src/http/server.rs` | bug |
| deployment-3 | `.env.example:12-14`, `.env.production.example:5-7`, `thorondor_cli/templates/env.example:12-14`, `thorondor_cli/deploy.py:165` | A new managed project and a production slice with the template's tags run first-party images `0.1.0`, which do not serve `/health`. Whatever waits for it, the dashboard's deployment included, fails after 120 seconds | Read: the tag has the digest of `git-1a86c95`, whose `orchestrator/app.py` has `/healthz` only. The source of the tag `2026.8.8` has no `/health` either; the images were not run | bug |
| deployment-4 | `scripts/deploy-llamacpp.ps1:89`, `scripts/deploy-llamacpp.sh:78`, `thorondor_cli/project.py:54-55`, `thorondor_cli/project.py:95-98` | `thorondor download-models` runs without `--project-dir`, so it writes about 1.3 GB to the managed project, and the script stops with "Still missing" | Read | bug |
| deployment-5 | `scripts/deploy-llamacpp.sh:119`, `scripts/deploy-llamacpp.sh:9`, `scripts/smoke.sh:10-21` | The smoke check gets only `SEARCH_URL`, runs `up -d` with `docker-compose.yml` and `bundled-models`, and replaces the llama.cpp containers | Read | bug |
| deployment-6 | `scripts/deploy.sh:60`, `scripts/deploy-llamacpp.sh:119` | "Permission denied" on a Linux checkout after the stack is up: both scripts execute `scripts/smoke.sh`, which Git stores with mode `100644` | Read, with `git ls-files -s` | bug |
| deployment-7 | `scripts/deploy.ps1:146-148` | A failed `config`, `build` or `up` goes unnoticed, and the health check can pass against older containers: `$LASTEXITCODE` is not checked | Read | bug |
| deployment-8 | `docker-compose.yml:210-222` | The first deployment with a model profile can fail the smoke check while the weights load: the model services have no health check, the orchestrator does not wait for them, and the check needs `stats.reranked=true` | Read | bug |
| deployment-9 | `docker-compose.yml:210-222` | The bundled model servers get no GPU unless NVIDIA is Docker's default runtime: there is no `gpus` and no device reservation, while the image asks for CUDA 12.9 or later in `NVIDIA_REQUIRE_CUDA` | Read | bug |
| deployment-10 | `docker-compose.yml:210-222` | Every new container of a bundled model server downloads about 2.3 GB again: the server stores models in `/data`, and Compose mounts no volume there | Read | bug |
| deployment-11 | `docker-compose.yml:188` | With a blank `CRAWL4AI_API_KEY`, Crawl4AI is healthy and unreachable, so every page read fails: it binds `127.0.0.1` without a token, and its health check runs inside the container | Read, in `deploy/docker/entrypoint.sh` at tag `v0.9.2` | bug |
| deployment-12 | `scripts/smoke.ps1:139-163`, `scripts/smoke.sh:48-68` | The smoke check passes when no embedding server is reachable, because `stats.embedding_degraded` is not read | Read | design |
| deployment-13 | `scripts/deploy.sh:9`, `scripts/deploy-llamacpp.sh:10-11`, `scripts/smoke.sh:12-13` | With another `ORCHESTRATOR_PORT`, the Bash scripts time out unless the URLs are set too, because the address `http://localhost:8080` is fixed | Read | bug |
| deployment-14 | `scripts/deploy.ps1:116`, `scripts/smoke.ps1:76`, `thorondor_cli/deploy.py:78-81` | With `ORCHESTRATOR_HOST=0.0.0.0`, the PowerShell scripts and the dashboard use the bind address as the client address and connect to `0.0.0.0`, which clients on Windows cannot reach | Not run | bug |
| deployment-15 | `docker-compose.yml:168`, `docker-compose.production.yml:172`, `thorondor_cli/assets/docker-compose.yml:160` | The base file mounts `./searxng` with write access, unlike the other two files. On Linux, SearXNG changes the owner of the folder in the checkout at each start | Read: `container/entrypoint.sh` of the pinned commit runs `chown -R` on it | bug |
| deployment-16 | `.env.example:12-18` | In a checkout, changing a `THORONDOR_*` image or the SearXNG folder does nothing, because `docker-compose.yml` builds or pins every image and mounts `./searxng` | Read | design |
| deployment-17 | `.env.production.example:31-33` | A changed `CRAWLER_USER_AGENT`, `CRAWLER_ROBOTS_USER_AGENT` or `CRAWL4AI_ALLOW_INTERNAL_URLS` in `.env` is overridden, because the production template repeats the three keys and is loaded last | Read | design |
| deployment-18 | `scripts/deploy.sh:8`, `scripts/smoke.sh:11`, `scripts/deploy.sh:37` | Bash cannot deploy without a profile: `${PROFILE:-bundled-models}` replaces an empty value, so the later test of the value is always true | Read | bug |
| deployment-19 | `.github/workflows/publish-images.yml:157-173` | The job `release` fails, so the digest file is not attached: the job has no checkout, no `GH_REPO` and no `--repo` | Executed: `gh release view` in a folder without a repository exits `1`. The runs for `v0.1.0` and `v2026.8.8` failed | bug |
| deployment-20 | `.github/workflows/publish-images.yml:9-12` | A run by hand with the default input moves the published tag `0.1.0` to the current source: `image_tag` defaults to `0.1.0`, and the tag exists | Read | bug |
| deployment-21 | `scripts/deploy.ps1:162-165` | After the last attempt with an unhealthy answer, `docker compose ps` is not shown, because `Write-Error` with `Stop` ends the script first | Read | free |
| deployment-22 | `scripts/deploy-llamacpp.sh:11`, `scripts/smoke.sh:13` | The two Bash defaults of `SEARCH_URL` differ: `/v1/search` and `/search` | Read | free |
| deployment-23 | `.env.production.example:15`, `.env.production.example:22` | The comments name one consumer as the owner of the network and the model servers, while the production slice works with any | Read | free |

## Engineering

| ID | Location | Effect | Evidence | Class |
|---|---|---|---|---|
| engineering-1 | `scripts/check-release-guard.sh:110-114`, `scripts/check-release-guard.sh:124-127`, `scripts/check-release-guard.ps1:162-165` | The guard compares the llama.cpp file and the two SearXNG files with their copies, but not `docker-compose.yml` with `thorondor_cli/assets/docker-compose.yml`, so a change to one file alone passes. The two differ today in more than the image lines | Executed: a changed copy passed the Bash guard in a scratch clone | design |
| engineering-2 | `scripts/check-release-guard.sh:129-146`, `scripts/check-release-guard.sh:177-181`, `scripts/check-release-guard.ps1:167`, `scripts/check-release-guard.ps1:208` | The guard renders without `--profile` and never renders `docker-compose.llamacpp.yml`, so the egress check never sees the model services: a change that adds one to a network of the crawler passes | Read | bug |
| engineering-3 | `scripts/check-release-guard.sh:37`, `scripts/check-release-guard.sh:62-67` | The guard misses a SearXNG or Text Embeddings Inference image without a digest in `docker-compose.yml`, a llama.cpp image without one, and digests that differ between the Compose file and the templates | Read | bug |
| engineering-4 | `scripts/check-release-guard.ps1:199-201`, `scripts/check-release-guard.sh:163` | The exit code of `sh -n scripts/install.sh` is not checked, so the PowerShell guard passes when the script has a syntax error; the Bash guard fails | Executed in a scratch clone: exit `0` against exit `2` | bug |
| engineering-5 | `scripts/check-release-guard.ps1:101`, `scripts/check-release-guard.ps1:167-171`, `scripts/check-release-guard.sh:4-5` | The PowerShell guard uses paths relative to the current folder, so it fails when it is started from another folder; the Bash guard changes to the root itself | Executed from `docs/` | bug |
| engineering-6 | `.github/workflows/sonar.yml:5-8` | The analysis starts only on a push to `dev` or by hand, and `dev` is not a branch of the remote, so no push starts it | Executed: `git branch -r` lists only `origin/main` | design |
| engineering-7 | `scripts/test-crawl-jobs-compose.sh:1` | No workflow runs the crawl-job recovery test | Read | design |
| engineering-8 | `orchestrator/requirements.lock`, `semantic-chunking-service/requirements.lock` | No script says how the locks are produced, so an update is a manual resolution for Linux | Read | design |
| engineering-9 | `scripts/check_requirement_locks.py:8` | The lock check covers the two services only. Nothing compares `uv.lock` with `pyproject.toml`, and no script or workflow installs from `uv.lock` | Read | design |
| engineering-10 | `orchestrator/tests/test_pipeline.py:440`, `orchestrator/fakes.py:64-67` | The test of the fakes asserts only that the classes exist, and leaves out the seams `MarkdownCleaner`, `StructuredDataExtractor` and `PageCacheRepository`. With no type checker, nothing compares a fake with its `Protocol`. `PartialPlanner` returns the same result as `FakePlanner` | Read | design |
| engineering-11 | `pyproject.toml:47-53` | Ruff is configured and no workflow or script runs it. `ruff check .` reports 365 violations outside `thorondor_cli/`, and `ruff format --check thorondor_cli` would reformat 16 files | Executed with Ruff 0.17.8 | design |
| engineering-12 | `sonar-project.properties:7` | SonarQube does not analyze `thorondor_cli/` | Read | free |

## Checked and not confirmed

| Location | Suspected effect | Result |
|---|---|---|
| `orchestrator/observability.py:106-107` | JSON log lines may mix with the JSON-RPC frames on the standard output of the in-process stdio server | Not reproduced: importing `orchestrator/mcp_server.py` makes the MCP SDK install a root handler on standard error, so the branch that writes to standard output is not taken |
