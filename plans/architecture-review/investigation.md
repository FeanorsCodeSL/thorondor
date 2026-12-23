# Investigation: Thorondor Architecture Slim-Down, Simplification & Hardening

Reviewed baseline: `b043c3e` (`dev`).
Initial findings independently verified (read-only) by OpenAI Codex (`codex-cli 0.179.0`, `gpt-6.3-astra`, reasoning effort `high`, session `01a2a307-4b8f-7b80-a738-507b58ab9ef0`).

> [!NOTE]
> A weakness that someone could exploit does not belong in this public file. Report any exploitable security issue privately as [SECURITY.md](../../SECURITY.md#reporting-a-vulnerability) specifies. All items here address correctness, operator safety, architecture, compatibility, and maintainability.

## Destination

Deliver one cohesive architecture-renewal Epic that slims Thorondor down to a focused, reliable, self-hosted **core web research service for AI agents** (live search, known-URL fetch, and bounded site map/crawl over REST and MCP):

- Remove off-by-default/secondary product surfaces (durable crawl jobs, page cache/diffing/target watches, structured & LLM-schema extraction, LLM query planner) and dead infrastructure (`bundled-models` TEI, `ssrf-proxy`, `searxng/limiter.toml`).
- Inline semantic chunking into `orchestrator` as an async internal module (removing the standalone `chunker` container, GHCR image, and `POST /chunk` service) and upgrade chunking + lexical scoring for Unicode/CJK text (`cluster-semantic@2`).
- Fix all confirmed runtime, deployment, uninstall, reranker, MCP, and smoke-check defects surfaced by the review and Codex verification, plus low-risk operational hardening (`ORCHESTRATOR_MEM_LIMIT`, DNS timeout, `mcp_proxy` pooling, SQLite schedule optimization, short-TTL SearXNG `/config` caching, production DNS documentation/checks, and release-guard Compose parity).
- Strictly preserve explicit, fail-fast environment configuration with **zero magic strings or fallback defaults in code** (ADR 0802).

## Decisions-so-far

### Scope & Architecture

- **Product scope & Epic boundary**: Slim Thorondor to core `search` / `fetch` / `map` / `crawl`, simplify architecture, and fix verified bugs in **one cohesive Epic** (superseding `plans/retained-proxy-removal/investigation.md`); leave remaining unrelated rows of `plans/documentation-findings/investigation.md` (TUI/envfile/harness/edge-case bugs) for a separate `/triage` pass afterward — Considered: keeping all secondary features; fixing bugs only; folding all `documentation-findings` rows into one mega-Epic. Rationale: Keeps this Epic cohesive and shippable while deleting removed subsystems automatically closes roughly a third of `documentation-findings`.
- **Exact removal cut-list**:
  - **Remove**:
    1. Durable crawl jobs (`/v1/crawl/jobs*`, `crawl_jobs.py`, `crawl_job_store.py`, `docker-compose.crawl-jobs-test.yml`, `scripts/test-crawl-jobs-compose.sh`, 13 env vars);
    2. Page cache, diffing & target watches (`page_cache.py`, `diffing.py`, `target_watch.py`, `TargetLocator`/`TargetState`/`TargetWatch`, 9 env vars — also moots `BUG-04` and lets `web_fetch` be annotated `read_only_hint=True`, superseding ADR 0617);
    3. Structured & LLM-schema extraction (`structured_extraction.py`, `structured_models.py`, `schema_contract.py`, `schema_extraction.py`, `clients/structured_extractor.py`);
    4. Retained `ssrf-proxy` (`ssrf-proxy/`, `egress-proxy`/`thorondor-egress-proxy`, 11 `PROXY_*` vars, `THORONDOR_EGRESS_PROXY_IMAGE` — supersedes `plans/retained-proxy-removal/investigation.md` and ADR 0517);
    5. Inert `searxng/limiter.toml` (and its CLI asset copy — closes `search-11`, deletes ADR 0107);
    6. Optional LLM query planner (`clients/planner.py`, `decompose`, `MAX_SUBQUERIES`, and all `LLM_ENDPOINT`/`LLM_MODEL`/`LLM_API_KEY` config across orchestrator and CLI — also moots `BUG-08` and supersedes ADRs 0108/0109).
  - **Keep**: `scripts/update-searxng.sh` (retained for operational SearXNG updates per ADR 0815).
- **Bundled model servers (TEI vs `llama.cpp`)**: Retire `bundled-models` (TEI); keep `llama.cpp` + BYO endpoints — Considered: fixing TEI `/rerank` (`texts` + array) and `--max-client-batch-size` alongside `llama.cpp`. Rationale: Eliminates `BUG-01` and `BUG-13`, removes CUDA-only `amd64` TEI friction, and makes `llama.cpp` the single local bundled option alongside BYO.
- **Chunking service boundary (`ARCH-03`)**: Inline `semantic-chunking-service` into `orchestrator` as an async internal module (offloading only NumPy/DP via `asyncio.to_thread`) and remove the standalone container, GHCR image (`thorondor-chunker`), lockfiles, and `POST /chunk` service — Considered: exposing `POST /chunk` on orchestrator; keeping a separate container with fixed async internals. Rationale: Loads no ML model (ADR 0402); removes a container, HTTP round-tripping of 200k-char pages, the sync-thread → daemon-event-loop bridge, `CHUNKER_URL`/`CHUNKER_API_KEY`/`CHUNKER_LOG_LEVEL`/`CHUNKER_MEM_LIMIT`, and the chunker egress half of `docker-compose.host-endpoints.yml` (`extra_hosts` for `orchestrator` on Linux still applies when using a host-local BYO server). Supersedes ADRs 0401, 0417, 0702 (chunker part), and 0807.
- **Target-egress boundary (`ARCH-01`, `ARCH-02`, ADR 0200 / ADR 0239)**: Keep Crawl4AI as the sole target-egress plane and fix its rough edges — Considered: adding a direct SSRF-pinned `httpx` fetcher inside `orchestrator` for `robots.txt`, sitemaps, and GitHub/Stack Exchange APIs. Rationale: Preserves the single untrusted-target trust boundary; fix `/robots.txt` fetches so `check_robots_txt=True` is not passed when fetching `robots.txt` itself, and add bounded frontier concurrency to `_crawl_pages`.

### Configuration & Contracts

- **Environment configuration policy (ADR 0802)**: Strictly retain explicit environment variables with **zero magic strings/values and zero fallback defaults in code**; every subsystem must require its needed config variables explicitly and fail to start if any is absent — Considered: Python defaults with a small `.env`. Rationale: Prevents silent misconfiguration when an operator forgets a required key. ADR 0802 will be updated with this explicit rationale at delivery close-out. Every new tuning knob introduced by this effort (`RERANKER_STAGE_TIMEOUT_S`, `ORCHESTRATOR_MEM_LIMIT`, `DNS_LOOKUP_TIMEOUT_S`, `SEARXNG_CONFIG_CACHE_TTL_S`, etc.) must be declared explicitly in `.env*.example`, Compose files, and `settings.py` with no code defaults. `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` move into strict `settings.py` loading and `thorondor_cli/assets/docker-compose.yml` (fixing `BUG-09` and removing the import-time default exception); `DEFAULT_TOKEN_BUDGET >= 1` is validated (`BUG-10`); single-value `MARKDOWN_EXTRACTOR` is removed while the three `trafilatura` boolean knobs remain explicit.
- **Contract compatibility (ADR 0604)**: Clean break in place while pre-1.0 (`0.0.0` / `0.1.0`) — Considered: bumping altered routes/envelopes to `/v2`; retaining stubbed fields on `v1`. Rationale: Pre-1.0 with no external consumers; keep `/v1/search`, `/search`, `/v1/fetch`, `/v1/map`, `/v1/crawl` and the 4 MCP tools cleanly stripped of removed features, and update ADR 0604 to note the pre-1.0 cleanup.
- **MCP encoding & response-size budget (`BUG-05`, ADR 0612)**: Switch `thorondor_mcp.py` `TextContent` serialization to `ensure_ascii=False` (keeping both `content` and `structured_content`) and eliminate redundant JSON serialization/validation passes in `app.py` and `mcp_server.py` — Considered: keeping `ensure_ascii=True` verbatim; dropping full JSON from `TextContent`. Rationale: Eliminates >4× non-ASCII `\uXXXX` bloat without breaking MCP clients that read `content[0].text`.

### Search, Chunking, Reranking & Operational Hardening

- **Reranker stage timeout & partial batches (`BUG-06`)**: Separate explicit `RERANKER_STAGE_TIMEOUT_S` from per-request `RERANKER_TIMEOUT_S` in `.env`, AND preserve finished batch scores on stage timeout (floor-scoring the timed-out batch per ADR 0121 rather than discarding batch 1) — Considered: keeping all-or-nothing fallback on stage timeout. Rationale: Matches existing partial-batch failure semantics in `RerankerClient` and stops a slow second batch from throwing away completed scores.
- **Missing reranker scores & error visibility (`BUG-11`)**: Reject scoreless reranker items instead of defaulting to `0.0`, and log reranker batch failures with structured warnings instead of silently swallowing `except Exception:`.
- **Multilingual / CJK handling (`BUG-07`)**: Fix **both** Unicode lexical tokenization in `selection.py`/`prefilter.py` AND CJK/non-space-aware chunking by introducing strategy version `cluster-semantic@2` with regenerated golden files (per ADR 0408 / ADR 0409) — Considered: fixing lexical tokenization only and deferring CJK chunking; deferring both. Rationale: Fixes poor CJK passage quality end-to-end; requires sharing the exact token counter between the inlined chunker and `orchestrator/assembly.py` (`_truncate_to_budget`) so passage truncation remains exact.
- **Operational hardening & hot-path improvements (`PERF-01`, `ARCH-04`, `ARCH-05`, `ARCH-08`, `ARCH-09`)**: Include all six low-risk improvements in this Epic:
  1. Add explicit `ORCHESTRATOR_MEM_LIMIT` in `.env` + Compose (replacing `CHUNKER_MEM_LIMIT`, sizing for in-process NumPy DP + Crawl4AI JSON envelopes);
  2. Add explicit `DNS_LOOKUP_TIMEOUT_S` in `url_safety.py` (preventing untimed `getaddrinfo` calls from blocking indefinitely);
  3. Reuse one pooled `httpx.AsyncClient` in `thorondor_cli/mcp_proxy.py`;
  4. Run `PRAGMA quick_check(1)` once at `SourceSchedule` startup (not on every 500 ms poll tick) and optimize transaction setup;
  5. Cache SearXNG `/config` with a short explicit `SEARXNG_CONFIG_CACHE_TTL_S` while preserving the post-wait engine-availability check invariant (`discovery-and-engines.md:83-85`, `test_discovery_stage.py:842`);
  6. Document and validate the production `app-network` DNS prerequisite (`ARCH-08`), and fix abandoned-reservation allowance accounting in `SourceSchedule` (`ARCH-09`).
- **Deploy scripts, uninstall safety, smoke check & dead-code hygiene (`BUG-02`, `BUG-03`, `BUG-12`, `OVER-03`, `OVER-04`)**:
  - Pass `--project-dir .` in `deploy-llamacpp.sh`/`.ps1`, mark `scripts/smoke.sh` executable (`100755`), forward active Compose/env/profile flags into `smoke.sh`, and update default deploy/smoke scripts to target `llama.cpp` (since TEI is retired).
  - Fix `smoke.sh`, `smoke.ps1`, and `smoke-check.md` prefilter boundary from `>= 50` to `> 50` (`BUG-12`).
  - Fix `thorondor uninstall` to check `.thorondor-managed` *before* tearing down containers/volumes, abort deletion when `docker compose down` fails, and remove only Thorondor-managed files/folders rather than blind `shutil.rmtree(root)` (`BUG-03`).
  - Move `mcp_conformance_profile.py` out of `orchestrator/` (and exclude `fakes.py`/tests from `orchestrator/Dockerfile`), delete dead `_page_from_payload`/`_page_from_item`/`_result_items` (migrating the 21 tests to `_outcome_from_payload`) and unused CLI probes (`probe_llm`, `list_models`), deduplicate `rewrite_host_for_docker`, and enforce Compose parity between `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` in both release guards (`engineering-1`).

## Open decisions

None. All blocking architectural, product-scope, contract, configuration, and operational decisions are settled and ready for `/spec`.

## Exploration & Evidence

### Codebase & configuration baseline (`b043c3e`)

Measured across tracked files (`git ls-files`), reporting both **nonblank** and **physical** line counts:

| Area | Source files | Nonblank src lines | Physical src lines | Test files | Nonblank test lines | Physical test lines |
|---|---:|---:|---:|---:|---:|---:|
| `orchestrator/` | 53 | 15,753 | 17,774 | 68 | 20,589 | 25,268 |
| `semantic-chunking-service/` | 11 | 1,414 | 1,693 | 9 | 947 | 1,259 |
| `ssrf-proxy/` | 1 | 298 | 353 | 0 | 0 | 0 |
| `thorondor_cli/` | 27 | 2,876 | 3,399 | 17 | 3,583 | 4,432 |
| `scripts/` (Python only) | 9 | 2,856 | 3,355 | 0 | 0 | 0 |
| Root modules (`thorondor_contracts.py`, `thorondor_mcp.py`) | 2 | 256 | 293 | 0 | 0 | 0 |
| **Total Python** | **103** | **23,453** | **26,867** | **94** | **25,119** | **30,959** |

- **Documentation (`docs/`):** 329 Markdown files (6,696 nonblank / 9,072 physical lines), including **222 numbered ADRs** (223 files in `docs/adr/` with `README.md`).
- **Largest non-test Python file:** `scripts/docs/check_knowledge_base.py` (1,019 nonblank / 1,194 physical lines). Overall largest Python file: `orchestrator/tests/test_crawl4ai_client.py` (1,763 nonblank / 2,066 physical lines).
- **Environment templates:** `.env.example` defines 142 distinct assigned keys (136 referenced in `docker-compose.yml`, 137 in `docker-compose.production.yml`, 140 in `thorondor_cli/assets/docker-compose.yml`).
- **Expected reduction from settled decisions:** 3 fewer containers (`chunker`, `egress-proxy`, `bundled-models` TEI), 2 fewer published GHCR images (`thorondor-chunker`, `thorondor-egress-proxy`), ~6,500+ non-test Python lines removed, 3 of 7 HTML parser paths eliminated (`_StructuredParser`, `_JsonLdParser`, `_TreeParser`), and ~55+ dead/retired env keys eliminated while keeping every surviving and new key 100% explicit.

### Critical technical invariants uncovered for `/spec`

1. **Shared tokenizer invariant (`cluster-semantic@2` + `assembly.py`):** `orchestrator/assembly.py:61-68` (`_truncate_to_budget`) currently requires `len(re.findall(r"\S+", item.chunk.text)) == item.chunk.token_count` and returns `None` on mismatch. When upgrading to `cluster-semantic@2` with CJK/non-space-aware token counting, both the inlined chunker and `assembly.py` MUST share the exact same token-span iterator so truncation preserves verbatim character offsets and `token_count` on both Latin and CJK text.
2. **Volume lifecycle after page-cache removal:** `docker-compose.yml` mounts `thorondor-page-cache:/var/lib/thorondor`. Even after `page_cache.py` and `crawl_job_store.py` are deleted, `DISCOVERY_STATE_PATH=/var/lib/thorondor/discovery-state.sqlite3` still persists there; `/spec` should decide whether to rename the volume to `thorondor-state` (safe since rest timers are transient) or keep the volume name.
3. **Config-contract discipline (ADR 0802):** `orchestrator/mcp_server.py:60-64,351-359` currently reads `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` directly from `os.environ` at import time with fallback defaults. Moving them into `Settings` requires wiring `mcp_http_app` transport security from `get_settings()` cleanly (or validating them via `load_settings()` without breaking test imports).
4. **Documentation governance timing (`docs/DOCUMENTATION_GOVERNANCE.md` Principle #6):** Per repository governance, `docs/adr/` and `GLOSSARY.md` record only **currently built behavior** and decisions about unbuilt work stay in `plans/<slug>/` until implementation. Accordingly, no `docs/adr/` or `GLOSSARY.md` files were mutated during `/investigate`; `/spec` will map every superseded/deleted ADR (including `0107`, `0108`, `0109`, `0210`–`0234`, `0300`–`0311`, `0401`, `0408`, `0417`, `0517`, `0604`, `0612`, `0617`, `0702`, `0802`, `0804`, `0807`, `0814`) and glossary term removal/update onto the delivery tickets so `python scripts/docs/check_knowledge_base.py` passes cleanly on every merge.

### Independent verification record

- **Reviewer:** OpenAI Codex (`codex-cli 0.179.0`, model `gpt-6.3-astra`, reasoning effort `high`, `-s read-only --ephemeral`, no timeout, session `01a2a307-4b8f-7b80-a738-507b58ab9ef0`).
- **Outcome:** 9 Confirmed, 14 Partially Confirmed / Nuanced, 0 Refuted across initial 23 IDs (`BUG-01`–`BUG-10`, `ARCH-01`–`ARCH-08`, `PERF-01`, `OVER-01`–`OVER-04`); 5 additional findings surfaced (`BUG-11`, `BUG-12`, `BUG-13`, `ARCH-09`, and `uninstall()` failed-shutdown gap) and independently cross-checked against repository source.

## Out of scope

Work we are intentionally **not** doing in this effort:

- **Hidden code defaults or magic values**: We will not replace explicit `.env` configuration with fallback defaults in code (ADR 0802 stays strictly enforced).
- **Repairing `bundled-models` (TEI) support**: We are retiring the TEI profile rather than fixing its reranker/batch incompatibilities.
- **Supporting a standalone `POST /chunk` HTTP API**: External standalone chunking callers will not be supported once chunking is folded into `orchestrator` and the `semantic-chunking-service` container is deleted.
- **Maintaining backwards compatibility for removed features**: Rather than keeping stubbed fields or bumping `/v2` routes, removed subsystems (crawl jobs, page cache/diff/watch, structured/schema extraction, LLM planner, `ssrf-proxy`, `searxng/limiter.toml`) are deleted cleanly in place.
- **Modifying or removing `scripts/update-searxng.sh`**: Left untouched as-is.
- **Direct target-site HTTP fetching from `orchestrator`**: We will not build a second outbound HTTP client beside Crawl4AI (ADR 0200 and ADR 0239 remain in place).
- **Unrelated items in `plans/documentation-findings/investigation.md`**: Remaining TUI, envfile, harness, and minor edge-case bugs outside this investigation are deferred to a separate `/triage` pass afterward.
- **Auth, user accounts, schedules, webhooks, or browser actions**: Still outside Thorondor's product scope (ADR 0601, ADR 0623).
