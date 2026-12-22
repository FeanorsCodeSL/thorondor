# Configuration
[Deployment](README.md) · [System specification](../README.md)

Every environment variable: its name, default, reader, validation and what a blank value does. Read this page before you add, rename or change a variable. What a variable changes in the product is described by the capability each section links.

## How a value reaches a process

1. Compose reads the env files. `--env-file` names them, a later file overrides an earlier one, and without the option Compose reads `.env`. A variable set in the shell that runs Compose overrides them all.
2. Compose replaces `${NAME}` in the Compose files. A service receives only the variables its `environment` block lists, so a new variable needs a line there.
3. The process reads its variables when it starts: the orchestrator in `load_settings` (`orchestrator/settings.py`), the chunking service in `semantic-chunking-service/chunking/settings.py`, the proxy in `ssrf-proxy/proxy.py`. A rejected value stops the process with an error, and `restart: unless-stopped` starts it again until the value is corrected.

## Rules

- Every key of `.env.example` stays present, with an optional one left blank. No Compose file uses a fallback such as `${NAME:-value}`; the release guard rejects one.
- Compose itself stops only for a missing key it reads as `${NAME?}`: `LLM_ENDPOINT`, `LLM_MODEL`, `LLM_API_KEY`, `DOMAIN_BLOCKLIST`, `DOMAIN_ALLOWLIST`, `SEARXNG_API_KEY`, `CRAWL4AI_API_KEY`, `CHUNKER_API_KEY`, `RERANKER_API_KEY` and `EMBEDDING_API_KEY`. For any other missing key Compose prints a warning and passes a blank value. That value stops Compose only where the table of [Compose-only keys](#read-by-compose-only) says so, so a `docker compose config` that exits `0` does not prove that the configuration is complete.
- In a `Blank` column, `error` means that the process stops with `RuntimeError`. A value outside its validation stops the process too, and a number that does not parse raises `ValueError`.
- `bool` accepts `1`, `true`, `yes`, `on`, `0`, `false`, `no` and `off` in any letter case. `list` is comma-separated.
- The dashboard edits a copy of the same templates; the [configurator](../configurator/README.md) describes which fields it shows. `thorondor_cli/templates/` holds copies that the release guard compares with the three templates.

## Orchestrator

The process reads these variables from its environment; the defaults are those of `.env.example`.

### Services and logging

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `LOG_LEVEL` | `INFO` | Level of the JSON log on standard output | A Python logging level name | error |
| `SEARXNG_URL` | `http://searxng:8080` | Base URL the search client calls | none | error |
| `CRAWL4AI_URL` | `http://crawl4ai:11235` | Base URL the crawl client calls | none | error |
| `CHUNKER_URL` | `http://chunker:8000` | Base URL the chunk client calls | none | error |
| `SEARXNG_API_KEY` | blank | Bearer token sent to `SEARXNG_URL`; the bundled SearXNG does not check it | none | No `Authorization` header |
| `CRAWL4AI_API_KEY` | blank | Bearer token sent to `CRAWL4AI_URL`; Compose also gives it to the `crawl4ai` service as `CRAWL4AI_API_TOKEN` | none | No `Authorization` header; [generated](secrets.md) by the deploy scripts |
| `CHUNKER_API_KEY` | blank | Bearer token sent to `CHUNKER_URL`; the bundled chunking service does not check it | none | No `Authorization` header |

### Reranker and chat model

[Model servers](model-servers.md) describes the endpoints and [search](../search/README.md) the use of the scores.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `RERANKER_ENDPOINT` | `http://reranker:80` | Base URL of the reranker | none | error |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Model name in the rerank request; the `bundled-models` profile also loads this Hugging Face model | none | error |
| `RERANKER_PATH` | `/rerank` | Path added to `RERANKER_ENDPOINT`; a missing leading `/` is added | none | error |
| `RERANKER_API_KEY` | blank | Bearer token sent to the reranker | none | No `Authorization` header |
| `RERANKER_BATCH_SIZE` | `32` | Passages in one rerank request | int, at least 1 | error |
| `RERANKER_TIMEOUT_S` | `30` | Deadline of the rerank stage and of each rerank request | int, at least 1 | error |
| `LLM_ENDPOINT` | blank | Base URL of an OpenAI-compatible chat server for query planning and `json_schema` extraction | none | Both features are off unless `LLM_ENDPOINT` and `LLM_MODEL` are set |
| `LLM_MODEL` | blank | Model name in the chat request | none | As `LLM_ENDPOINT` |
| `LLM_API_KEY` | blank | Bearer token sent to the chat server | none | No `Authorization` header |

### Search

[Search](../search/README.md) describes the behavior, and [URL safety](../url-safety/README.md) the domain lists.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `DISCOVERY_OPEN_SOURCES` | `mwmbl` | Program interfaces that every sub-query asks, by their SearXNG engine name; [Sources](../search/discovery-and-engines.md#sources) | list, lower-cased | None is asked |
| `DISCOVERY_ENGINES` | `duckduckgo,yahoo,seznam` | Search engines of which every sub-query asks at most two, by their SearXNG engine name | list, lower-cased | None is asked |
| `DISCOVERY_ENGINE_PAUSE_S` | `10` | Shortest pause between two requests to one engine of `DISCOVERY_ENGINES`; up to 4 seconds are added at random | float, at least 0 | error |
| `DISCOVERY_REST_S` | `3600,21600,86400` | Seconds that a source rests after its first, second and every further refusal in a row; the last value repeats | list of floats, each above 0 | error |
| `DISCOVERY_STATE_PATH` | `/var/lib/thorondor/discovery-state.sqlite3` | SQLite file with the pauses and rests of the sources, in the `thorondor-page-cache` volume; its folder is created | none | error |
| `DISCOVERY_BROWSER_BACKUP_ENABLED` | `true` | Opens the result page of DuckDuckGo in the browser of Crawl4AI when the other sources bring too few URLs; [Browser backup](../search/browser-backup.md) | bool | error |
| `DEFAULT_TOKEN_BUDGET` | `4000` | Token budget of a search without a budget or a profile | int | error |
| `MAX_URLS` | `6` | Pages read by a search without a count or a profile | int, 1 to 20 | error |
| `MAX_SUBQUERIES` | `3` | Sub-queries of one search | int, 1 to 8 | error |
| `RELEVANCE_SCORE_FLOOR` | `0.0` | After a successful rerank only passages with a score above this value stay; `0.0` drops scores of zero and below | float | error |
| `EVIDENCE_QUALITY_ENABLED` | `false` | Turns on the evidence-quality gate | bool | error |
| `DOMAIN_BLOCKLIST` | blank | Domains the operator blocks | list, lower-cased | No blocked domain |
| `DOMAIN_ALLOWLIST` | blank | Domains the operator allows | list, lower-cased | No listed domain |
| `ALLOWLIST_ONLY` | `false` | Accepts only the domains of `DOMAIN_ALLOWLIST` | bool | error |
| `SEARCH_PROFILE_QUICK_TOKEN_BUDGET` | `2000` | Token budget of the `quick` profile | int, at least 1 | error |
| `SEARCH_PROFILE_QUICK_MAX_URLS` | `5` | Pages read by the `quick` profile | int, 1 to 20 | error |
| `SEARCH_PROFILE_QUICK_MAX_PASSAGES` | `5` | Passages returned by the `quick` profile | int, at least 1 | error |
| `SEARCH_PROFILE_RESEARCH_TOKEN_BUDGET` | `8000` | Token budget of the `research` profile | int, at least 1 | error |
| `SEARCH_PROFILE_RESEARCH_MAX_URLS` | `12` | Pages read by the `research` profile | int, 1 to 20 | error |
| `SEARCH_PROFILE_RESEARCH_MAX_PASSAGES` | `20` | Passages returned by the `research` profile | int, at least 1 | error |
| `SEARCH_PROFILE_DEEP_TOKEN_BUDGET` | `16000` | Token budget of the `deep` profile | int, at least 1 | error |
| `SEARCH_PROFILE_DEEP_MAX_URLS` | `20` | Pages read by the `deep` profile | int, 1 to 20 | error |
| `SEARCH_PROFILE_DEEP_MAX_PASSAGES` | `40` | Passages returned by the `deep` profile | int, at least 1 | error |

### Page cleaning

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `MARKDOWN_EXTRACTOR` | `trafilatura` | Library that cleans a page | `trafilatura` | error |
| `MARKDOWN_EXTRACTOR_FAVOR_RECALL` | `true` | Trafilatura option `favor_recall` | bool | error |
| `MARKDOWN_EXTRACTOR_INCLUDE_COMMENTS` | `false` | Trafilatura option `include_comments` | bool | error |
| `MARKDOWN_EXTRACTOR_INCLUDE_TABLES` | `true` | Trafilatura option `include_tables` | bool | error |
| `MARKDOWN_EXTRACTOR_DEDUPLICATE` | `true` | Trafilatura option `deduplicate` | bool | error |

### Crawling

[Page fetch](../page-fetch/README.md) describes the crawl client.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `CRAWL_CONCURRENCY` | `12` | Pages requested from Crawl4AI at once, in the whole process; the [browser backup](../search/browser-backup.md#flow) adds at most one | int, 1 to 20 | error |
| `CRAWL_PER_HOST_CONCURRENCY` | `3` | Pages requested at once from one host | int, at least 1 | error |
| `CRAWL_PAGE_TIMEOUT_S` | `15` | Longest time the browser may take for one page; [Crawl4AI](upstream-components.md#crawl4ai) caps it at 60 seconds | int, at least 1 | error |
| `CRAWL_TIMEOUT_S` | `25` | Deadline of all pages that one call requests together, the wait for a slot included | int, at least 2 | error |
| `CRAWL_RESPECT_ROBOTS_TXT` | `true` | Sent to Crawl4AI as `check_robots_txt` with every request of a site map, crawl or crawl job. It does not affect a [requested page](../page-fetch/crawl4ai-client.md#identities) | bool | error |
| `CRAWLER_USER_AGENT` | `ThorondorBot/1.0 (+https://github.com/FeanorsCodeSL/thorondor)` | User agent sent to Crawl4AI with every request of a site map, crawl or crawl job | One line with an `http` or `https` contact URL | error |
| `CRAWLER_ROBOTS_USER_AGENT` | `ThorondorBot` | Token matched against `robots.txt` groups | `[A-Za-z][A-Za-z0-9._-]*`, contained in `CRAWLER_USER_AGENT` | error |

### Request limits

[Agent interface](../agent-interface/README.md) describes the refusals and their status codes.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `MAX_REQUEST_BODY_BYTES` | `32768` | Largest REST or MCP request body | int, at least 1 | error |
| `MAX_RESPONSE_BODY_BYTES` | `2097152` | Largest REST or MCP response body | int, at least 1 | error |
| `MAX_CONTENT_BYTES` | `262144` | Largest content that a fetch, crawl or crawl job returns for one page: Markdown, and raw HTML when it was requested | int, 1 to `MAX_RESPONSE_BODY_BYTES` | error |
| `MAX_CRAWL_RESPONSE_BYTES` | `40000000` | Largest Crawl4AI answer read for one page | int, at least 1 | error |
| `SEARCH_ROUTE_DEADLINE_S` | `150` | Deadline of a whole search | float, above 0 | error |
| `FETCH_ROUTE_DEADLINE_S` | `60` | Deadline of a whole fetch | float, above 0 | error |
| `MAP_ROUTE_DEADLINE_S` | `90` | Deadline of a whole site map | float, above 0 | error |
| `SITE_CRAWL_ROUTE_DEADLINE_S` | `120` | Deadline of a whole synchronous crawl | float, above 0 | error |
| `DISCOVERY_TIMEOUT_S` | `30` | Deadline of query planning, and of all steps of discovery together | float, above 0 | error |
| `CHUNK_TIMEOUT_S` | `45` | Deadline of the chunking stage; pages that were split before it are kept | float, above 0 | error |
| `CHUNK_CONCURRENCY` | `4` | Chunk requests at once, in the whole process | int, at least 1 | error |
| `MAX_INFLIGHT_SEARCHES` | `4` | Searches at once, in the whole process | int, at least 1 | error |
| `MAX_INFLIGHT_FETCHES` | `8` | Fetches at once | int, at least 1 | error |
| `MAX_INFLIGHT_MAPS` | `4` | Site maps at once | int, at least 1 | error |
| `MAX_INFLIGHT_CRAWLS` | `2` | Synchronous crawls at once | int, at least 1 | error |
| `ADMISSION_WAIT_S` | `30` | Longest wait of a search, fetch, site map, crawl or job API request for a free slot, before a refusal | float, at least 0 | error |
| `ADMISSION_RETRY_AFTER_S` | `1` | `Retry-After` value of a refusal | int, at least 1 | error |
| `MAX_INTERNAL_FANOUT` | `20` | Cap on the internal requests one call fans out to | int, at least the largest of `MAX_URLS`, `MAX_SUBQUERIES`, `CRAWL_CONCURRENCY`, `CHUNK_CONCURRENCY` and every `SEARCH_PROFILE_*_MAX_URLS` | error |

- Keep `SEARCH_ROUTE_DEADLINE_S` at or above the sum of `DISCOVERY_TIMEOUT_S`, `CRAWL_TIMEOUT_S`, `CHUNK_TIMEOUT_S` and `RERANKER_TIMEOUT_S`, which its default covers. With `LLM_ENDPOINT` and `LLM_MODEL` set, query planning takes up to a further `DISCOVERY_TIMEOUT_S` before discovery: raise the value to cover that too.
- The [stdio proxy](../agent-interface/stdio-routes.md#wait-for-an-answer) reads the four route deadlines, `ADMISSION_WAIT_S` and `MAX_RESPONSE_BODY_BYTES` from its own environment. Give a proxy on another machine the changed values too.

### Site map and crawl

[Site crawl](../site-crawl/README.md) describes the behavior.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `SITE_DEFAULT_DELAY_S` | `0.5` | Smallest delay between two requests to one host | float, at least 0 | error |
| `SITE_MAX_JITTER_S` | `0.25` | Largest extra delay added to it | float, at least 0 | error |
| `SITE_MAX_COOLDOWN_S` | `300` | Cap of the computed backoff after a `403` or `429` | int, at least 1 | error |
| `ROBOTS_CACHE_TTL_S` | `86400` | Lifetime of a cached robots policy | int, 1 to 86400 | error |
| `MAX_ROBOTS_BYTES` | `262144` | Largest `robots.txt` read | int, 1 to `MAX_CONTENT_BYTES` | error |
| `MAX_SITEMAP_BYTES` | `262144` | Largest sitemap document read | int, 1 to `MAX_CONTENT_BYTES` | error |
| `MAX_SITEMAP_ENTRIES` | `500` | Entries read from one sitemap document | int, 1 to 500 | error |
| `MAX_SITEMAP_DOCUMENTS` | `16` | Sitemap documents read by one call | int, 1 to `MAX_INTERNAL_FANOUT` | error |

### Page cache and diffs

[Page fetch](../page-fetch/README.md) describes the behavior. Both databases live in the `thorondor-page-cache` volume, mounted at `/var/lib/thorondor`.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `PAGE_CACHE_ENABLED` | `false` | Turns on the page cache | bool | error |
| `PAGE_CACHE_PATH` | `/var/lib/thorondor/page-cache.sqlite3` | SQLite file of the page cache | none | error |
| `PAGE_CACHE_TTL_S` | `300` | Time a record is fresh | int, at least 1 | error |
| `PAGE_CACHE_STALE_S` | `900` | Extra time a stale record may be served to a request that allows it | int, at least 0 | error |
| `PAGE_CACHE_RETENTION_S` | `604800` | Time a record is kept | int, at least `PAGE_CACHE_TTL_S` plus `PAGE_CACHE_STALE_S` | error |
| `PAGE_CACHE_RAW_HTML_ENABLED` | `false` | Allows raw HTML in the cache | bool | error |
| `PAGE_DIFF_MAX_INPUT_LINES` | `2000` | Lines per version a detailed diff accepts | int, at least 1 | error |
| `PAGE_DIFF_MAX_OPERATIONS` | `1000000` | Old lines times new lines a detailed diff accepts | int, at least 1 | error |
| `PAGE_DIFF_MAX_OUTPUT_LINES` | `24` | Lines a diff returns per list | int, 1 to 24 | error |

### Crawl jobs

[Site crawl](../site-crawl/README.md) describes the behavior.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `CRAWL_JOBS_ENABLED` | `false` | Turns on durable crawl jobs | bool | error |
| `CRAWL_JOB_PATH` | `/var/lib/thorondor/crawl-jobs.sqlite3` | SQLite file of the jobs | none | error |
| `CRAWL_SYNC_MAX_PAGES` | `10` | Page count advertised as `synchronous_max_pages`; it limits nothing | int, 1 to 20 | error |
| `CRAWL_JOB_RETENTION_S` | `86400` | Time a finished job keeps its results | int, at least 1 | error |
| `CRAWL_JOB_EXPIRED_TOMBSTONE_S` | `3600` | Time an expired job is still reported as expired | int, at least 1 | error |
| `CRAWL_JOB_MAX_ATTEMPTS` | `3` | Attempts of one job | int, 1 to 5 | error |
| `CRAWL_JOB_RETRY_BASE_S` | `1` | First retry delay; it doubles per attempt, up to 30 seconds | float, 0 to 60 | error |
| `CRAWL_JOB_ATTEMPT_DEADLINE_S` | `600` | Deadline of one attempt | float, 1 to 3600 | error |
| `CRAWL_JOB_MAX_RECORDS` | `100` | Jobs the database holds | int, 1 to 10000 | error |
| `CRAWL_JOB_RAW_HTML_ENABLED` | `false` | Allows raw HTML in job results | bool | error |
| `CRAWL_JOB_MAX_INFLIGHT_REQUESTS` | `16` | Job API requests at once | int, 1 to 128 | error |
| `CRAWL_JOB_RESULT_PAGE_MAX_ITEMS` | `10` | Items in one result page | int, 1 to 20 | error |
| `CRAWL_JOB_RESULT_PAGE_MAX_BYTES` | `524288` | Bytes in one result page | int, 1 to half of `MAX_RESPONSE_BODY_BYTES` | error |

### MCP transport

`orchestrator/mcp_server.py` reads both variables itself. An absent key acts like a blank one. [Agent interface](../agent-interface/README.md) describes the check. The managed Compose file of the dashboard does not pass them.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `MCP_ALLOWED_HOSTS` | `127.0.0.1:*,localhost:*,[::1]:*,thorondor:*,orchestrator:*` | `Host` values `/mcp` accepts | list | The same list, from `orchestrator/mcp_server.py` |
| `MCP_ALLOWED_ORIGINS` | `http://127.0.0.1:*,http://localhost:*,http://[::1]:*,http://thorondor:*,http://orchestrator:*` | `Origin` values `/mcp` accepts | list | The same list, from `orchestrator/mcp_server.py` |

## Address policy

The orchestrator reads the `URL_SAFETY_*` lists and the `egress-proxy` service the `PROXY_*` lists. Neither process starts with a category outside the accepted names, an invalid address, or an IPv4 network in a network list. [URL safety](../url-safety/README.md) describes the policy.

| Variable | Default | Purpose | Accepted names |
|---|---|---|---|
| `URL_SAFETY_BLOCKED_IP_CATEGORIES` | `loopback,link_local,private,reserved,multicast,unspecified` | Address categories the orchestrator refuses | `loopback`, `link_local`, `private`, `reserved`, `multicast`, `unspecified` |
| `URL_SAFETY_BLOCKED_SPECIAL_IPS` | `169.254.169.254,fd00:ec2::254` | Single addresses the orchestrator refuses | IPv4 and IPv6 addresses |
| `URL_SAFETY_NAT64_NETWORKS` | `64:ff9b::/96` | Networks whose embedded IPv4 address is checked as NAT64 | IPv6 networks |
| `URL_SAFETY_SIX_TO_FOUR_NETWORKS` | `2002::/16` | Networks whose embedded IPv4 address is checked as 6to4 | IPv6 networks |
| `URL_SAFETY_IPV4_COMPAT_NETWORKS` | `::/96` | Networks whose embedded IPv4 address is checked as IPv4-compatible | IPv6 networks |
| `PROXY_BLOCKED_IP_CATEGORIES` | `loopback,link_local,private,reserved,multicast,unspecified` | Address categories the proxy refuses | `loopback`, `link_local`, `private`, `reserved`, `multicast`, `unspecified` |
| `PROXY_BLOCKED_SPECIAL_IPS` | `169.254.169.254,fd00:ec2::254` | Single addresses the proxy refuses | IPv4 and IPv6 addresses |
| `PROXY_NAT64_NETWORKS` | `64:ff9b::/96` | As `URL_SAFETY_NAT64_NETWORKS`, for the proxy | IPv6 networks |
| `PROXY_SIX_TO_FOUR_NETWORKS` | `2002::/16` | As `URL_SAFETY_SIX_TO_FOUR_NETWORKS`, for the proxy | IPv6 networks |
| `PROXY_IPV4_COMPAT_NETWORKS` | `::/96` | As `URL_SAFETY_IPV4_COMPAT_NETWORKS`, for the proxy | IPv6 networks |

## Chunking service

Compose passes these variables to the `chunker` service. [Chunking](../chunking/README.md) describes the behavior.

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `CHUNKER_LOG_LEVEL` | `INFO` | Log level; the service reads it as `LOG_LEVEL` | A Python logging level name | error |
| `CHUNKER_DEFAULT_STRATEGY_VERSION` | `cluster-semantic@1` | Strategy of a request that names none; an unknown value fails each request, not the start | none | error |
| `CHUNKER_MAX_SEGMENTS_DP` | `10000` | Largest segment count for the similarity matrix | int | error |
| `REWARD_CACHE_MAX_SIZE` | `100000` | Entries of the reward cache | int | error |
| `EMBEDDING_ENDPOINT` | `http://embedding:80` | Base URL of the embedding server ([URL rule](model-servers.md#endpoint-contracts)) | none | error |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Model name in the embedding request; the `bundled-models` profile also loads this Hugging Face model | none | error |
| `EMBEDDING_API_KEY` | blank | Bearer token sent to the embedding server | none | No `Authorization` header |
| `EMBEDDING_BATCH_SIZE` | `64` | Texts in one embedding request | int, at least 1 | error |
| `EMBEDDING_CONCURRENCY` | `16` | Embedding requests at once, in the whole process; the [llama.cpp template](#llamacpp-template) sets `1` | int, at least 1 | error |
| `EMBEDDING_TIMEOUT_S` | `30` | Time for all embedding requests of one text; keep it below `CHUNK_TIMEOUT_S`, so that the [fallback](../chunking/fallbacks.md) arrives in time | float, above 0 | error |

## Egress proxy

| Variable | Default | Purpose | Validation | Blank |
|---|---|---|---|---|
| `PROXY_LOG_LEVEL` | `INFO` | Log level | A Python logging level name | error |
| `PROXY_HOST` | `0.0.0.0` | Address the proxy listens on inside its container | none | error |
| `PROXY_PORT` | `8888` | Port the proxy listens on | int, 1 to 65535 | error |
| `PROXY_MAX_HEADER_BYTES` | `65536` | Largest request header | int, at least 1 | error |
| `PROXY_READ_CHUNK_BYTES` | `4096` | Bytes per read of the header | int, at least 1 | error |
| `PROXY_RELAY_CHUNK_BYTES` | `65536` | Bytes per read while it relays | int, at least 1 | error |

## SearXNG and Crawl4AI

| Variable | Default | Read by | Purpose | Blank |
|---|---|---|---|---|
| `SEARXNG_BASE_URL` | `http://searxng:8080/` | `searxng` | Public base URL SearXNG writes into its own links | No check in this repository |
| `SEARXNG_SECRET` | blank | `searxng` | SearXNG's `server.secret_key` | [Generated](secrets.md) by the deploy scripts |
| `CRAWL4AI_ALLOW_INTERNAL_URLS` | `false` | `crawl4ai` | `false` keeps Crawl4AI's own check of target addresses on; the release guard accepts no other value | Keep `false` |

## Read by Compose only

No process receives these variables. "Base" is `docker-compose.yml`, "production" is `docker-compose.production.yml` and "managed" is `thorondor_cli/assets/docker-compose.yml`. The base file builds the first-party images and holds the pins of Crawl4AI and the model servers, so of the `THORONDOR_*` keys it reads only `THORONDOR_SEARXNG_IMAGE`.

| Variable | Default | Read by stack | Purpose | Blank |
|---|---|---|---|---|
| `ORCHESTRATOR_HOST` | `127.0.0.1` | Base, managed | Host address on which port `8080` of the orchestrator is published; `deploy.ps1`, `smoke.ps1` and the dashboard also connect to it | Always set it: `deploy.ps1` and `smoke.ps1` stop on a blank value |
| `ORCHESTRATOR_PORT` | `8080` | Base, managed | Host port of the orchestrator | Always set it: `deploy.ps1` and `smoke.ps1` stop on a blank value |
| `CHUNKER_MEM_LIMIT` | `768m` | All | [Memory limit](compose-stacks.md#container-limits) of the chunking service | Compose stops |
| `CRAWL4AI_MEM_LIMIT` | `3g` | All | [Memory limit](compose-stacks.md#container-limits) of Crawl4AI | Compose stops |
| `EMBEDDING_MODEL_REVISION` | `5617a9f61b028005a4858fdac845db406aefb181` | Base, managed | Hugging Face revision that the bundled `embedding` service loads | The server receives an empty `--revision` |
| `RERANKER_MODEL_REVISION` | `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` | Base, managed | Hugging Face revision that the bundled `reranker` service loads | The server receives an empty `--revision` |
| `THORONDOR_ORCHESTRATOR_IMAGE` | `ghcr.io/feanorscodesl/thorondor-orchestrator:0.1.0` | Production, managed | Orchestrator image | Compose stops |
| `THORONDOR_CHUNKER_IMAGE` | `ghcr.io/feanorscodesl/thorondor-chunker:0.1.0` | Production, managed | Chunking service image | Compose stops |
| `THORONDOR_EGRESS_PROXY_IMAGE` | `ghcr.io/feanorscodesl/thorondor-egress-proxy:0.1.0` | Production, managed | Egress proxy image | Compose stops |
| `THORONDOR_TEI_IMAGE` | [pinned digest](upstream-components.md) of `ghcr.io/huggingface/text-embeddings-inference` | Managed | Image of both bundled model servers | Compose stops when the profile is on |
| `THORONDOR_SEARXNG_IMAGE` | [pinned digest](upstream-components.md) of `searxng/searxng` | All | SearXNG image; [the SearXNG update](upgrades.md#let-searxng-update-itself) changes it in the env file of a deployment | Compose stops |
| `THORONDOR_CRAWL4AI_IMAGE` | [pinned digest](upstream-components.md) of `unclecode/crawl4ai` | Production, managed | Crawl4AI image | Compose stops |
| `THORONDOR_SEARXNG_CONFIG_DIR` | `./searxng` | Production, managed | Host folder mounted read-only at `/etc/searxng` | Compose stops |

`THORONDOR_APP_NETWORK` is read by the production stack only and is in its template only.

## Production template

`.env.production.example` is loaded after `.env.example`, so each key below replaces the value of the first file.

| Variable | `.env.production.example` | `.env.example` |
|---|---|---|
| `THORONDOR_ORCHESTRATOR_IMAGE` | `ghcr.io/feanorscodesl/thorondor-orchestrator:0.1.0` | the same |
| `THORONDOR_CHUNKER_IMAGE` | `ghcr.io/feanorscodesl/thorondor-chunker:0.1.0` | the same |
| `THORONDOR_EGRESS_PROXY_IMAGE` | `ghcr.io/feanorscodesl/thorondor-egress-proxy:0.1.0` | the same |
| `THORONDOR_TEI_IMAGE` | [pinned digest](upstream-components.md) of `ghcr.io/huggingface/text-embeddings-inference` | the same |
| `THORONDOR_SEARXNG_IMAGE` | [pinned digest](upstream-components.md) of `searxng/searxng` | the same |
| `THORONDOR_CRAWL4AI_IMAGE` | [pinned digest](upstream-components.md) of `unclecode/crawl4ai` | the same |
| `THORONDOR_APP_NETWORK` | `app-network` | absent |
| `THORONDOR_SEARXNG_CONFIG_DIR` | `./searxng` | the same |
| `EMBEDDING_ENDPOINT` | `http://embedding:8000` | `http://embedding:80` |
| `EMBEDDING_MODEL` | `bge-m3` | `BAAI/bge-m3` |
| `RERANKER_ENDPOINT` | `http://reranker:8000` | `http://reranker:80` |
| `RERANKER_MODEL` | `bge-reranker-v2-m3` | `BAAI/bge-reranker-v2-m3` |
| `RERANKER_PATH` | `/rerank` | the same |
| `CHUNKER_URL` | `http://thorondor-chunker:8000` | `http://chunker:8000` |
| `CRAWL4AI_ALLOW_INTERNAL_URLS` | `false` | the same |
| `CRAWLER_USER_AGENT` | `ThorondorBot/1.0 (+https://github.com/FeanorsCodeSL/thorondor)` | the same |
| `CRAWLER_ROBOTS_USER_AGENT` | `ThorondorBot` | the same |

## llama.cpp template

`docker-compose.llamacpp.yml` reads the keys of `.env.llamacpp.example`, except `EMBEDDING_CONCURRENCY`, which the base file passes to the chunking service; the [deploy scripts](deploy-scripts.md) also read the two `*_MODEL` keys. The overlay sets `EMBEDDING_ENDPOINT`, `RERANKER_ENDPOINT` and `RERANKER_PATH` itself, so their values in `.env` have no effect with it.

| Variable | Default | Purpose | Blank |
|---|---|---|---|
| `LLAMACPP_IMAGE` | [pinned digest](upstream-components.md) of the server image `ghcr.io/ggml-org/llama.cpp` | Image of both model servers | Compose stops |
| `LLAMACPP_EMBEDDING_MODEL` | `/models/bge-m3.gguf` | Container path of the embedding file; `/models` is the host folder `models/` | The deploy script stops |
| `LLAMACPP_EMBEDDING_ALIAS` | `bge-m3` | Value the chunking service receives as `EMBEDDING_MODEL` | The chunking service stops |
| `LLAMACPP_EMBEDDING_POOLING` | `cls` | `--pooling` of the embedding server | No check in this repository |
| `LLAMACPP_EMBEDDING_CONTEXT` | `8192` | `-c` of the embedding server | No check in this repository |
| `EMBEDDING_CONCURRENCY` | `1` | Replaces the value of `.env`, because this file is loaded after it | The chunking service stops |
| `LLAMACPP_RERANKER_MODEL` | `/models/bge-reranker-v2-m3.gguf` | Container path of the reranker file | The deploy script stops |
| `LLAMACPP_RERANKER_ALIAS` | `bge-reranker-v2-m3` | Value the orchestrator receives as `RERANKER_MODEL` | The orchestrator stops |
| `LLAMACPP_RERANKER_CONTEXT` | `8192` | `-c` of the reranker | No check in this repository |
| `LLAMACPP_BATCH` | `8192` | `-b` of the reranker; the embedding server does not receive it | No check in this repository |
| `LLAMACPP_UBATCH` | `8192` | `-ub` of both servers | No check in this repository |

## Scripts and host programs

These variables come from the shell that starts the program, not from an env file.

| Variable | Read by | Default | Purpose |
|---|---|---|---|
| `COMPOSE_FILE` | `scripts/deploy.sh`, `scripts/smoke.sh` | `docker-compose.yml` | The one Compose file the script uses |
| `PROFILE` | The deploy and smoke scripts, except `scripts/deploy-llamacpp.ps1` | `bundled-models`; `llamacpp-models` in `scripts/deploy-llamacpp.sh` | Compose profile |
| `HEALTH_URL` | All deploy and smoke scripts | [Per script](deploy-scripts.md#how-the-two-platforms-differ) | Address that is polled |
| `SEARCH_URL` | All of them except `scripts/deploy.sh`, which leaves it to `scripts/smoke.sh` | [Per script](deploy-scripts.md#how-the-two-platforms-differ) | Address of the smoke search |
| `SKIP_SMOKE` | `scripts/deploy.sh`, `scripts/deploy-llamacpp.sh` | `0` | `1` skips the smoke check |
| `INVESTIGATION` | `scripts/smoke.sh` | `false` | `true` sends the two investigation searches |
| `COMPOSE_PROJECT_NAME` | Docker Compose | The `name: thorondor` of the Compose file | Compose project the command acts on |
| `DOCKER` | `scripts/update-searxng.sh` | `docker` | The Docker command, for a host that needs a prefix such as `sudo -n docker` |
| `SEARXNG_START_TIMEOUT_S` | `scripts/update-searxng.sh` | `180` | Longest wait in whole seconds until a SearXNG is healthy |
| `SEARXNG_START_POLL_S` | `scripts/update-searxng.sh` | `3` | Seconds between two looks at a starting candidate, at least 1 |
| `PYTHON` | `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1` | `python3` in Bash, `python` in PowerShell | Interpreter of the checks |
| `SONAR_HOST_URL`, `SONAR_TOKEN` | `scripts/sonar.ps1` | none, required | SonarQube server and token |
| `SONAR_SCANNER_HOME` | `scripts/sonar.ps1` | none | Folder of the scanner when it is not on `PATH` |
| `THORONDOR_HOME` | `thorondor` | `~/.thorondor` | Folder of the managed project |
| `THORONDOR_BASE_URL` | `thorondor-mcp` | `http://localhost:8080` | Orchestrator the proxy calls |
| `THORONDOR_API_KEY` | `thorondor-mcp` | none | Bearer token for a proxy in front of the orchestrator; the orchestrator does not check it |
| `MAX_RESPONSE_BODY_BYTES` | `thorondor-mcp` | `DEFAULT_MAX_RESPONSE_BODY_BYTES` of `thorondor_contracts.py` | Largest response read; an int of at least 1. Set it to the value of the orchestrator |

## Decision

- [Every environment key is explicit](../../adr/0802-explicit-environment-keys.md)
