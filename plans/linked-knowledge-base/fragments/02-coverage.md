# Ticket 02: coverage

Line numbers are those of commit `c831736`. Target pages are relative to `docs/specification/`. "Defaults" are the values of environment variables, which `deployment` owns.

## Legacy passages

| Passage | Outcome | Target or reason |
|---|---|---|
| `AGENTS.md:16` | moved | `search/discovery-and-engines.md`, "SearXNG" |
| `AGENTS.md:25-26` | moved | `search/README.md`; the entry points are linked in `agent-interface/README.md`. Non-persistence: `search/response-assembly.md`, "What is kept" |
| `AGENTS.md:99` | moved | No persistent index or vector store: `search/response-assembly.md`, "What is kept"; checked with `test_default_search_never_accesses_page_cache` and by reading `orchestrator/pipeline.py` |
| `AGENTS.md:100-101` | moved | Search is live and not stored: `search/response-assembly.md`, "What is kept". Map, crawl and fetch belong to their capabilities |
| `AGENTS.md:102` | moved | Evidence, not prose: `search/response-assembly.md` |
| `AGENTS.md:103` | linked | The untrusted label: `search/response-assembly.md`, "Limits", and `agent-interface/README.md` |
| `AGENTS.md:104-105` | moved | Evidence IDs: `search/evidence-identity.md` |
| `AGENTS.md:108` | moved | SearXNG stays unmodified: `search/discovery-and-engines.md`, "SearXNG" |
| `AGENTS.md:160-161` | moved | The sentence on SearXNG: `search/discovery-and-engines.md`, "SearXNG" |
| `README.md:3-7` | moved | The search half of the overview: `search/README.md`. The comparison with hosted services is left to the root `README.md` |
| `README.md:18-34` | moved | `search/README.md`, "How it behaves" |
| `README.md:46` | moved | `search/discovery-and-engines.md`; the mount belongs to `deployment/README.md`, because the base file mounts the folder read-write |
| `README.md:242-286` | linked | Request examples: `agent-interface/README.md` |
| `README.md:288-301` | linked | Field table: `agent-interface/README.md`. The behavior of `decompose`, `freshness`, `domains` and the limits is in `search/query-planning.md`, `search/discovery-and-engines.md`, `search/url-selection.md` and `search/response-assembly.md` |
| `README.md:303-389` | linked | Response fields: `agent-interface/README.md` |
| `README.md:391-406` | moved | `search/degraded-modes.md`, `search/discovery-and-engines.md`, `search/url-selection.md`, `search/passage-selection-and-reranking.md` and `search/response-assembly.md`; corrected: a failed sub-query also makes `discovery_status` `degraded` or `unavailable` |
| `README.md:408` | moved | `search/degraded-modes.md`, "Empty responses" |
| `README.md:410` | moved | `search/evidence-identity.md` |
| `README.md:412` | linked | The alias: `agent-interface/README.md` |
| `README.md:678-692` | linked | Defaults: `deployment/README.md`. How a limit is resolved: `search/response-assembly.md`. Corrected: `MAX_SUBQUERIES` above 3 has no effect (`search/query-planning.md`) |
| `README.md:698` | linked | Default: `deployment/README.md` |
| `README.md:746-754` | linked | Defaults: `deployment/README.md`. Use: `search/cleaning-and-deduplication.md` |
| `README.md:776-788` | linked | Defaults: `deployment/README.md`. Use: `search/passage-selection-and-reranking.md`; corrected: `0.0` does not disable the relevance floor |
| `README.md:790-796` | linked | Defaults: `deployment/README.md`. Use: `search/query-planning.md`. Schema extraction belongs to `page-fetch` |
| `README.md:815-821` | linked | Defaults: `deployment/README.md`. Use in a search: `search/url-selection.md`; corrected: `domains` cannot add to `DOMAIN_ALLOWLIST` |
| `README.md:851` | moved | `search/discovery-and-engines.md`, "Limits"; corrected: the bundled SearXNG checks no token |
| `README.md:910-911` | moved | `search/degraded-modes.md`, "Reranker" |
| `README.md:925-926` | moved | The meaning of `all_crawls_failed`: `search/degraded-modes.md`, "Page reading". The advice on operating Crawl4AI belongs to `deployment` |
| `README.md:928-929` | moved | `search/degraded-modes.md`, "Discovery". Where to read container logs belongs to `deployment` |
| `docs/architecture/overview.md:1-7` | dropped | A general introduction; `search/README.md` states the scope |
| `docs/architecture/overview.md:9-10` | moved | `search/response-assembly.md`, "What is kept"; `search/README.md` |
| `docs/architecture/overview.md:11` | moved | `search/discovery-and-engines.md`, "Limits"; corrected: sub-queries reach public search engines by default |
| `docs/architecture/overview.md:59-61` | moved | `search/discovery-and-engines.md` |
| `docs/architecture/overview.md:79-81` | moved | The use of the reranker: `search/passage-selection-and-reranking.md`. The containers belong to `deployment` |
| `docs/architecture/overview.md:83-85` | moved | Query decomposition: `search/query-planning.md`; corrected: at most three sub-queries. Schema extraction belongs to `page-fetch` |
| `docs/architecture/overview.md:104-114` | moved | `search/query-planning.md`, `search/discovery-and-engines.md`, `search/url-selection.md`. The request ID belongs to `agent-interface`, the address rules to `url-safety` |
| `docs/architecture/overview.md:116` | moved | `search/url-selection.md`; corrected: the per-domain limit depends on `max_urls` |
| `docs/architecture/overview.md:118` | linked | `page-fetch/README.md`; the effect of a failed page is in `search/degraded-modes.md` |
| `docs/architecture/overview.md:120-122` | moved | `search/cleaning-and-deduplication.md` |
| `docs/architecture/overview.md:124` | moved | `search/evidence-identity.md`, `search/degraded-modes.md`, "Chunking service"; corrected: a 4xx answer skips the page |
| `docs/architecture/overview.md:126-130` | moved | `search/passage-selection-and-reranking.md`; corrected: `0.0` does not disable the relevance floor |
| `docs/architecture/overview.md:132-134` | moved | `search/response-assembly.md` |
| `docs/architecture/overview.md:158-160` | moved | `search/discovery-and-engines.md`, "Engines" |
| `docs/architecture/overview.md:164` | moved | `search/passage-selection-and-reranking.md`, "Reranker answers" |
| `docs/architecture/overview.md:166` | moved | Query decomposition: `search/query-planning.md`. Schema extraction belongs to `page-fetch` |
| `docs/architecture/overview.md:168` | moved | `search/url-selection.md`; the rules for domain lists outside a search belong to `url-safety` |
| `docs/architecture/overview.md:174-175` | moved | `search/response-assembly.md`, "What is kept" |
| `docs/architecture/overview.md:180` | moved | `search/discovery-and-engines.md`, "Limits"; corrected: SearXNG queries public engines by default |
| `docs/architecture/pipeline-workflow.md:1-58` | moved | `search/README.md`, "How it behaves"; corrected: pages are chunked at the same time, up to `CHUNK_CONCURRENCY` |
| `docs/architecture/pipeline-workflow.md:84-142` | moved | `search/README.md` and `search/degraded-modes.md`, "Empty responses"; corrected: the floor can empty the result, the chunker stage has its own reason, `decompose` `false` skips the planner |
| `docs/architecture/pipeline-workflow.md:144-165` | moved | `search/degraded-modes.md`, "Discovery" and "Reranker" |
| `docs/architecture/pipeline-workflow.md:167-182` | linked | `chunking/README.md`; the effect on the response is in `search/degraded-modes.md`, "Chunking service" |
| `docs/architecture/pipeline-workflow.md:184-186` | moved | `search/degraded-modes.md`, "Page reading"; corrected: `stats.fetch_outcomes` reports each URL |
| `docs/architecture/pipeline-workflow.md:210-212` | moved | The search part: `search/degraded-modes.md` |
| `docs/architecture/url-identity-and-outcomes.md:1-7` | moved | The document and evidence part: `search/evidence-identity.md`. URL roles belong to `url-safety` |
| `docs/architecture/url-identity-and-outcomes.md:26` | moved | Only that a search uses `normalize_url`: `search/discovery-and-engines.md`, "Merge". The serializer belongs to `url-safety` |
| `docs/architecture/url-identity-and-outcomes.md:34-53` | moved | `search/evidence-identity.md`; the raw Markdown sentence is in `search/response-assembly.md`, "Raw Markdown" |
| `docs/architecture/url-identity-and-outcomes.md:55-59` | moved | `search/citation-metadata.md`; the sitemap date is dropped, because no code outside the tests passes it |
| `docs/architecture/url-identity-and-outcomes.md:61` | moved | `search/cleaning-and-deduplication.md` |
| `docs/architecture/configuration-reference.md:11` | linked | `deployment/README.md` |
| `docs/architecture/configuration-reference.md:36-37` | linked | Defaults: `deployment/README.md`. Effect of each deadline: `search/degraded-modes.md` |
| `docs/architecture/configuration-reference.md:46` | linked | Default: `deployment/README.md`. Use: `search/cleaning-and-deduplication.md` |
| `docs/architecture/configuration-reference.md:82-96` | linked | Defaults: `deployment/README.md`. Use: `search/query-planning.md`, `search/response-assembly.md` |
| `docs/architecture/configuration-reference.md:102` | linked | Default: `deployment/README.md`. Use: `search/response-assembly.md` |
| `docs/architecture/configuration-reference.md:118-126` | linked | Defaults: `deployment/README.md`. Use: `search/cleaning-and-deduplication.md` |
| `docs/architecture/configuration-reference.md:148-160` | linked | Defaults: `deployment/README.md`. Use: `search/passage-selection-and-reranking.md`; corrected: `0.0` does not disable the relevance floor |
| `docs/architecture/configuration-reference.md:162-168` | linked | Defaults: `deployment/README.md`. Use: `search/query-planning.md` |
| `docs/architecture/configuration-reference.md:195-201` | linked | Defaults: `deployment/README.md`. Use in a search: `search/url-selection.md` |
| `docs/architecture/configuration-reference.md:231` | linked | `deployment/README.md`; what the token is for: `search/discovery-and-engines.md`, "Limits" |
| `docs/architecture/configuration-reference.md:290` | moved | `search/url-selection.md`; corrected: an empty `DOMAIN_ALLOWLIST` selects nothing even when the request names `domains` |
| `docs/architecture/configuration-reference.md:291` | moved | `search/query-planning.md`; corrected: without `LLM_MODEL` the planner is `IdentityPlanner` |
| `docs/architecture/configuration-reference.md:292` | moved | The effect of a wrong `RERANKER_PATH` is that of a failed reranker: `search/degraded-modes.md`, "Reranker". The path of each model server belongs to `deployment` |
| `docs/architecture/configuration-reference.md:295-313` | moved | `search/response-assembly.md`, "Limits of a request" |
| `docs/architecture/configuration-reference.md:315-322` | linked | Field limits: `agent-interface/README.md` |
| `docs/architecture/configuration-reference.md:324-330` | linked | Profile defaults: `deployment/README.md` |
| `docs/architecture/dependencies.md:1-25` | dropped | The graph; the calls of a search are in the topics, and those of other capabilities in their pages |
| `docs/architecture/dependencies.md:58` | moved | The use of trafilatura: `search/cleaning-and-deduplication.md`. Version and license: `THIRD-PARTY-NOTICES.md` and the lock file |
| `docs/architecture/dependencies.md:103` | moved | `search/discovery-and-engines.md`, "Flow"; corrected: `X-Real-IP` is a constant, and `SEARXNG_API_KEY` is sent when set |
| `docs/architecture/dependencies.md:105` | moved | `search/cleaning-and-deduplication.md`, `search/evidence-identity.md` |
| `docs/architecture/dependencies.md:107` | moved | `search/passage-selection-and-reranking.md`, `search/degraded-modes.md` |
| `docs/architecture/dependencies.md:108` | moved | Query planning: `search/query-planning.md`. Schema extraction belongs to `page-fetch` |
| `docs/architecture/dependencies.md:109` | moved | `search/discovery-and-engines.md`, "Limits" |
| `docs/architecture/security.md:12` | moved | How the query reaches SearXNG: `search/discovery-and-engines.md`, "Flow". The statement about SQL and shell commands is dropped, because a search uses neither |
| `docs/architecture/security.md:64-74` | linked | `url-safety/README.md`; use in a search: `search/url-selection.md`, with the same corrections as `README.md:815-821` |
| `docs/architecture/security.md:82-84` | linked | `agent-interface/README.md` owns logging; `search/response-assembly.md`, "What is kept", names the event of a search and promises nothing about other log lines |
| `docs/architecture/security.md:133` | moved | `search/discovery-and-engines.md`, "Limits"; the network belongs to `url-safety` |
| `docs/architecture/deployment.md:428` | moved | Only that no corpus exists: `search/response-assembly.md`, "What is kept". The rest belongs to `deployment` |

## Decision candidates

| Candidate | Record, or reason for none |
|---|---|
| SearXNG runs unmodified over HTTP | `0100` |
| Discovery sits behind the `SearchDiscovery` interface | `0100`; the interfaces in general belong to `engineering` |
| The JSON response format is enabled | `0101` |
| `keep_only` restricts SearXNG to seven engines | `0102` |
| Scraped engines by default, API-backed engines by choice | `0103` |
| No direct engine adapters, no breakers and no latency per engine | `0104` |
| Engine failures are reported as `degraded` or `unavailable` | `0105` |
| The constant header `X-Real-IP: 127.0.0.1` | `0106` |
| The limiter trusts and passes `172.16.0.0/12` | `0107` |
| Query planner optional, identity by default | `0108` |
| Planner output capped at three | `0109`; found in the code and in the deleted plan 04 |
| Cap the URL count before crawling | `0110` |
| A rank score replaces a missing score | `0111`; found in the code and in the deleted reviews |
| Best upstream score; no reciprocal rank fusion | `0112` |
| Lexical weight of 0.25 in URL selection | `0113` |
| Engine and domain diversity, and the per-domain limit | `0114`; found in the code |
| Partial crawls are tolerated | `0115` |
| trafilatura before chunking | `0116`; found in the code |
| Exact deduplication on the full document | `0117` |
| Pre-filter of 50 chunks before reranking | `0118` for the limit, `0119` for the way it chooses |
| Rerank against the original query | `0120` |
| Floor score for chunks the reranker did not score | `0121`; found in the code and in the deleted reviews |
| SearXNG and the chunker fail the call; the reranker degrades | `0122` |
| A page refused with a 4xx status is skipped | `0123`; found in the code and in the deleted reviews |
| No automatic retries between stages | `0124` |
| Budget by tokens, not passage count | `0125` |
| Strict relevance floor, only on reranked scores | `0126`; found in the code |
| Evidence-quality gate off by default | `0127` |
| Separate limits for evidence, diagnostics and raw Markdown | `0128`; found in the web-intelligence plan |
| Selected-first truncation of URL diagnostics | `0129` |
| Request-owned telemetry | `0130` |
| Empty results are a successful response with a reason | `0131`; the status code belongs to `agent-interface` |
| No persistent corpus | `0132` |
| Evidence, not prose | `0133`; from the deleted plan 04 |
| `document_id` hashes the final URL and the full cleaned Markdown | `0134` |
| Exact slices and evidence IDs across the orchestrator and the chunker | `0135` |
| Metadata keeps source and conflicts; dates are never guessed | `0136`; found in the web-intelligence plan |
| Raw Markdown matched by `source_id` | `0137`; found in the code and in the deleted reviews |
| One place resolves the limits | `0138`; found in the code and in the deleted reviews |
| Three search profiles | `0139`; found in the code |
| Closed reason codes; REST and MCP call one function; the `/search` alias; deadlines cancel pending work | None here: `agent-interface` owns the paths |
| Separate services; pipeline stages behind Protocols; no code from reference projects | None here: `engineering` owns the conventions |
| A declared canonical URL is untrusted; URL roles; SearXNG has its own egress | None here: `url-safety` owns the paths. The effect on a citation is in `0136` |
| SearXNG image pinned by digest; read-only mount in the production and CLI files; health check on `/healthz` | None here: `deployment` owns the Compose files |
| The CLI copies managed assets once | None here: `configurator` owns `thorondor_cli/project.py` |
| Sitemap `lastmod` is never a publication date | None here: `site-crawl` owns sitemaps |
