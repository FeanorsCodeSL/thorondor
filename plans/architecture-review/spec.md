# Specification: Thorondor Architecture Slim-Down, Simplification & Hardening

Background and discovery record: [investigation.md](investigation.md).

> [!NOTE]
> This file lives in a public repository. All items below describe product scope, correctness, operator safety, architecture, compatibility, and maintainability; report any exploitable weakness privately per [SECURITY.md](../../SECURITY.md#reporting-a-vulnerability).

## Problem & Destination

Thorondor currently carries substantial off-by-default product surfaces (durable crawl jobs, page cache/diffing/target watches, structured and LLM-schema extraction, an optional LLM query planner), unused or incompatible infrastructure (a retained `ssrf-proxy` container, an inert `searxng/limiter.toml`, a broken `bundled-models` TEI profile, and a standalone `semantic-chunking-service` container that loads no ML model), and verified runtime, multilingual, serialization, deployment, and uninstall defects.

The destination is a focused, reliable, self-hosted **core web research service for AI agents** offering four clean operations over REST and MCP (`search`, `fetch`, `map`, and `crawl`):

- **Base stack reduced to three services**: `orchestrator` (with in-process async semantic chunking), `searxng`, and `crawl4ai`.
- **Single bundled model-server option**: `llama.cpp` (`llamacpp-models` profile) alongside external bring-your-own (BYO) endpoints; one published first-party container image (`thorondor-orchestrator`) containing runtime code only.
- **Clean pre-1.0 `/v1` contracts**: secondary storage, extraction, and planner surfaces deleted cleanly in place with explicit rejection of retired arguments; `web_fetch` annotated as read-only; MCP responses encoded as UTF-8 without ASCII escaping bloat and free of redundant application-level serialization passes.
- **Multilingual accuracy and pipeline resilience**: `cluster-semantic@2` as the sole production chunking strategy with a shared Unicode/CJK tokenizer across chunking, lexical scoring, and response assembly; a single authoritative reranker stage deadline preserving completed batches on timeout; bounded site-crawl concurrency with deterministic frontier/redirect/politeness rules and clean `/robots.txt` fetches; isolated bounded DNS lookups, lean SQLite schedule checks, refunded abandoned source-reservation allowances, short-TTL SearXNG `/config` caching with explicit wait detection, and pooled stdio MCP HTTP connections.
- **Strict explicit configuration and safe operations**: zero magic strings or code fallback defaults in the server and Compose files (ADR 0802 enforced uniformly, including `MCP_ALLOWED_HOSTS`/`MCP_ALLOWED_ORIGINS`, non-blank `${ORCHESTRATOR_MEM_LIMIT:?}`, finite-number validation, and explicit scoping of standalone client ergonomics), ownership-manifest `thorondor uninstall` with Compose project verification, incompatible legacy-project detection with an explicit upgrade guide, fixed cross-platform `llama.cpp` deploy/smoke scripts, production network DNS guidance and static topology checks, and automated Compose parity enforcement in the release guard.

## User Stories

Non-Configurator capabilities use `US-01` through `US-13`. Existing [Configurator product contracts](../../docs/specification/stories.md) modified by this effort use their established identifiers (`PRJ-05`, `DSH-01`, `MDL-03`, `SET-02`, `DEP-02`; `MDL-01` is retired with the TEI profile).

### Core Agent Capabilities & Contracts

#### `US-01` — Focused core research operations without secondary storage or planner surfaces

As an AI agent calling Thorondor over REST or MCP, I want Thorondor to expose only live web search, known-URL fetch, site map, and bounded site crawl—without background crawl jobs, page caching, diffing, target watches, structured or schema extraction, or query-planner decomposition—so that every call runs predictably against the live web and returns clean evidence.

- **AC1:** Calling `POST /v1/search`, `POST /search`, `POST /v1/fetch`, `POST /v1/map`, `POST /v1/crawl`, or any of the four MCP tools (`web_search`, `web_fetch`, `web_map`, `web_crawl`) succeeds with clean responses containing no crawl-job, cache, change, diff, watch, or structured-extraction fields, and all retired `/v1/crawl/jobs*` routes return HTTP 404.
- **AC2:** Live searches run the caller's query directly without invoking an external chat model, and known-URL fetches always read pages live without creating or reading a local page-cache database.
- **AC3:** Supplying any removed request argument (`decompose`, `structured_formats`, `extraction_schema`, `force_refresh`, `stale_while_revalidate`, or `watch`) is rejected with HTTP 422 over REST and an argument error over both MCP transports, and duplicate `capabilities` entries remain rejected.

#### `US-02` — Read-only tool annotation on `web_fetch`

As an AI agent client evaluating tool safety annotations, I want `web_fetch` to advertise itself as read-only alongside `web_search`, `web_map`, and `web_crawl`, so that agents and users do not see spurious write warnings for known-URL reads.

- **AC1:** Listing tools over `/mcp` or `thorondor-mcp` reports `readOnlyHint: true` and `openWorldHint: true` for all four tools (`web_search`, `web_fetch`, `web_map`, and `web_crawl`).

### In-Process Chunking & Multilingual Quality

#### `US-03` — In-process semantic chunking without a separate container

As an operator running Thorondor, I want text chunking to execute inside the orchestrator process instead of a separate chunking container, so that there is one fewer container to operate and large pages are no longer sent across an extra HTTP hop, while keeping semantic grouping, bounded memory usage, and automatic size-based fallback when the embedding server is unavailable.

- **AC1:** Running a search splits cleaned multi-segment page Markdown inside the orchestrator using the configured embedding server, producing exact verbatim passage spans, `document_id`, `evidence_id`, and `section_heading` values.
- **AC2:** When the embedding server is unreachable, slow, or returns an error, chunking falls back cleanly to size-based grouping marked with `embedding_degraded: true` while preserving exact verbatim spans.
- **AC3:** When a page exceeds the segment cap for full pairwise optimization, chunking uses adjacent-segment grouping without exhausting container memory; concurrent DP computations are bounded so peak memory stays within `ORCHESTRATOR_MEM_LIMIT`; pages exceeding 200,000 characters are shortened cleanly and counted in `stats.pages_shortened`.

#### `US-04` — Accurate scoring, chunking, and budget truncation for multilingual and CJK text

As an agent searching or reading Chinese, Japanese, Korean, Cyrillic, Arabic, or accented-Latin web pages, I want URL selection, candidate prefiltering, semantic chunking, and token-budget trimming to understand non-Latin and unspaced text instead of ignoring non-ASCII words or counting an entire CJK paragraph as one token.

- **AC1:** For queries in Chinese, Japanese, Korean, Cyrillic, Arabic, and accented Latin scripts—including single-character CJK queries and voiced kana or Hangul text—matching URLs and candidate chunks receive positive lexical preference over unrelated candidates with equal upstream scores during URL selection and candidate prefiltering (when more than 50 candidates exist).
- **AC2:** Long CJK and mixed-script documents split at natural punctuation and size boundaries under `cluster-semantic@2` (the sole production strategy) into bounded chunks rather than collapsing into one giant chunk.
- **AC3:** Trimming a CJK or mixed-script passage to fit a tight `token_budget` returns a valid, non-empty verbatim prefix whose `token_count`, `start_index`, `end_index`, and `evidence_id` match the exact slice of the cleaned Markdown.

### MCP Serialization, Strict Configuration & Reranking Reliability

#### `US-05` — Compact UTF-8 MCP responses without redundant application-level serialization

As an agent retrieving non-ASCII web evidence over MCP or REST, I want tool responses to transmit native UTF-8 text without ASCII `\uXXXX` escaping inflation and without redundant application-level serialization or re-validation passes.

- **AC1:** MCP tool results emit native UTF-8 characters in `content[0].text` alongside `structuredContent`, keeping non-ASCII response byte counts close to their natural UTF-8 size so international content does not fail prematurely with `response_body_too_large`.
- **AC2:** Oversized REST and MCP responses continue to be refused cleanly with `response_body_too_large` rather than truncated, measured against the exact UTF-8 byte budget of the complete response.

#### `US-06` — Strict fail-fast server and Compose configuration with zero hidden defaults

As an operator configuring Thorondor, I want every setting the orchestrator or Compose stack relies on—including MCP allowed hosts/origins, chunking/embedding settings, reranker stage timeout, container memory limits, DNS timeout, and search-engine config cache lifetime—to be explicitly declared in the environment templates and validated at startup with zero fallback defaults in server code or Compose files.

- **AC1:** Omitting or blanking any required server setting (including `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS`, `RERANKER_STAGE_TIMEOUT_S`, `DNS_LOOKUP_TIMEOUT_S`, `SEARXNG_CONFIG_CACHE_TTL_S`, or an unknown `CHUNKER_DEFAULT_STRATEGY_VERSION`) stops orchestrator startup immediately and names the offending variable; omitting or blanking `ORCHESTRATOR_MEM_LIMIT` stops Compose immediately.
- **AC2:** Setting `DEFAULT_TOKEN_BUDGET <= 0` or `> 16000`, `RERANKER_STAGE_TIMEOUT_S < RERANKER_TIMEOUT_S`, `DNS_LOOKUP_TIMEOUT_S <= 0`, `SEARXNG_CONFIG_CACHE_TTL_S < 0`, or any non-finite float (`NaN`, `inf`, `-inf`) fails startup immediately.
- **AC3:** Managed deployments enforce the configured `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` identically to checkout deployments, while `GET /health` continues to respond without external dependencies, and standalone client defaults (`thorondor-mcp` and `thorondor` CLI) are explicitly scoped as a documented client-side exception.

#### `US-07` — Authoritative reranker stage timeout with partial-batch preservation and strict score validation

As an agent running a search whose passages span multiple reranker batches, I want a timeout during a later batch to preserve the scores already returned by earlier batches instead of throwing them away, and I want missing or malformed reranker scores to be rejected and logged instead of silently scored as zero.

- **AC1:** When batch 1 of a multi-batch rerank finishes and batch 2 exceeds the stage deadline, the search completes with `stats.reranked: true`, `stats.reranker_floor_filled: true`, and `stats.reranker_batches_failed >= 1`, keeping batch 1's real scores and placing only unscored passages at the floor score below the lowest received score.
- **AC2:** When no batch finishes before the stage deadline (or all batches fail), the search degrades to position fallback (`stats.reranked: false`) with accurate attempted and failed batch counts.
- **AC3:** When any reranker response item lacks a valid finite numeric score (including `null`, `bool`, missing key, `NaN`, or `Inf`), the entire batch is rejected rather than defaulting to `0.0`, and every failed or timed-out batch writes a structured JSON warning log containing the batch index and error reason without raw query text.

### Site Crawl Efficiency & Operational Hardening

#### `US-08` — Concurrent, deterministic site crawling without redundant `robots.txt` self-checks

As an agent mapping or crawling a site, I want Thorondor to fetch queued pages concurrently within configured concurrency, politeness, and page-count limits, and to fetch `robots.txt` without asking the browser service to re-check robots rules on `robots.txt` itself.

- **AC1:** Fetching `/robots.txt` sends `check_robots_txt: false` to Crawl4AI while preserving the configured site-crawler user agent, and regular site-crawl pages continue to honor `CRAWL_RESPECT_ROBOTS_TXT`.
- **AC2:** Mapping or crawling a site with multiple queued pages executes page fetches concurrently up to configured bounds while never exceeding `max_pages`, maintaining deterministic frontier/redirect/result handling, honoring host spacing and `403`/`429` cooldowns at actual dispatch time, and marking unattempted queued URLs cancelled with `page_limit_reached` when the page limit is reached.

#### `US-09` — Isolated bounded DNS lookups preventing worker exhaustion

As an operator running Thorondor, I want stalled DNS lookups during URL safety checks to fail closed within `DNS_LOOKUP_TIMEOUT_S` on a dedicated bounded worker pool so that stuck resolver calls can neither hang requests indefinitely nor starve discovery scheduling or chunking work.

- **AC1:** Any host lookup taking longer than `DNS_LOOKUP_TIMEOUT_S` fails closed so the target URL is rejected without blocking the event loop.
- **AC2:** Repeated stalled DNS lookups stay isolated from SQLite scheduling and chunking workers and fail closed when the DNS pool is saturated, leaving unrelated operations responsive.

#### `US-10` — Lean discovery scheduling, refunded abandoned allowances, and short-TTL engine config caching

As an operator running Thorondor continuously, I want source scheduling to verify SQLite integrity only when opening or recreating the database file, unused reservations to refund their allowance count, and SearXNG engine-capability lookups to be cached briefly while always noticing engines removed during a reservation wait.

- **AC1:** Repeated polling ticks on an already-initialized SQLite schedule file skip `CREATE TABLE IF NOT EXISTS` and `PRAGMA quick_check(1)`, while a newly created, replaced, or corrupt database file still runs full initialization and recovery.
- **AC2:** When a reserved discovery source is cancelled or disappears before a search request is sent, its allowance count is refunded (while keeping existing pause rules), whereas a dispatched request that gets no answer retains both its pause and allowance accounting.
- **AC3:** SearXNG `/config` answers are cached for `SEARXNG_CONFIG_CACHE_TTL_S` seconds (with `0` disabling caching); an immediately granted reservation skips redundant `/config` calls, while a reservation that waited refreshes `/config` so any engine removed during the wait is never queried.

#### `US-11` — Pooled HTTP connections in the `thorondor-mcp` stdio proxy

As an agent calling Thorondor repeatedly through `thorondor-mcp`, I want the stdio proxy to reuse one HTTP client across tool calls instead of creating a new connection pool on every call, and to close it cleanly on exit.

- **AC1:** Sequential tool calls over `thorondor-mcp` reuse one shared `httpx.AsyncClient` while honoring each route's configured answer timeout and closing the client cleanly when the stdio server exits.

### Simplified Deployment, Parity Guards & Production Hygiene

#### `US-12` — Streamlined three-service stack with `llama.cpp`, clean runtime image, and legacy-upgrade detection

As an operator deploying Thorondor, I want a three-service base stack (`orchestrator`, `searxng`, `crawl4ai`) with `llama.cpp` as the single local model-server profile alongside external BYO endpoints—without the retired TEI profile, the unused `egress-proxy` container, or the inert `searxng/limiter.toml` file—with a single clean published container image and clear detection if an older managed folder needs upgrading.

- **AC1:** Base, `llamacpp-models`, and production Compose stacks render cleanly with only `orchestrator`/`searxng`/`crawl4ai` (+ `embedding`/`reranker` under `llamacpp-models`), persistent volume `thorondor-state`, no `egress-proxy`, no `chunker`, no `bundled-models`, and no `searxng/limiter.toml`.
- **AC2:** `.github/workflows/publish-images.yml` builds and publishes only `thorondor-orchestrator`, and `orchestrator/Dockerfile` ships runtime code only (excluding `orchestrator/tests/`, `orchestrator/fakes.py`, and `scripts/mcp_conformance_profile.py`).
- **AC3:** `thorondor doctor` and the dashboard detect incompatible older managed project files referencing retired services (`chunker`, `egress-proxy`, or `bundled-models`) and report an explicit upgrade issue pointing to the upgrade guide without overwriting any user files.

#### `US-13` — Reliable cross-platform deploy/smoke scripts, enforced Compose parity, and production DNS verification

As an operator deploying Thorondor from a checkout or managed install, I want the deploy and smoke scripts on Linux/macOS and Windows to download models into the active checkout, default to `llama.cpp` while still supporting explicit BYO deployment, verify prefiltering accurately on strictly more than 50 chunks, enforce parity between checkout and packaged Compose files, and validate network prerequisites for production URL safety DNS.

- **AC1:** `scripts/deploy-llamacpp.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/deploy.sh`, `scripts/deploy.ps1`, `scripts/smoke.sh` (executable `100755`), and `scripts/smoke.ps1` default to the `llama.cpp` stack, prepare missing GGUF files in `./models/` via `thorondor --project-dir . download-models` when `llamacpp-models` is active, support explicit BYO deployment (`PROFILE=""`), propagate Compose exit failures, and forward active Compose files, env files, profile, and URLs cleanly into smoke execution.
- **AC2:** `scripts/smoke.sh` and `scripts/smoke.ps1` require prefilter reduction only when `chunks_produced > 50` (accepting `<= 50` without false failure).
- **AC3:** Both release-guard scripts run `scripts/check_compose_parity.py` (failing on any structural drift between `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` outside the explicit field allowlist), verify `orchestrator/Dockerfile` excludes test/fake modules, and run `scripts/check_compose_egress.py` verifying the control peer joins a network not marked `internal: true`, paired with a documented live host check for external `app-network` DNS reachability.

### Updated Configurator Product Contract Stories

These existing stories in `docs/specification/configurator/stories/` are updated by their delivering tickets (`MDL-01` is removed from `models.md` when `bundled-models` is retired):

#### `PRJ-05` — Delete the managed project safely and keep the command (updated in `install-and-project.md`)

As a person uninstalling Thorondor, I want uninstall to verify ownership of both the project folder and the active Docker deployment before stopping containers or deleting volumes, abort preserving all files if Docker is unavailable or shutdown fails, delete only files Thorondor created, and report what was removed and kept.

- **AC1:** Given an unmanaged directory, a source checkout, or a folder whose `.thorondor-managed` lacks an ownership manifest, when I run `thorondor uninstall`, then Thorondor refuses immediately without calling Docker and exits `1`.
- **AC2:** Given a managed project where Docker is unavailable, where the running Compose project belongs to a different working directory, or where `docker compose down --volumes --remove-orphans` returns non-zero, when I run `thorondor uninstall`, then Thorondor aborts with exit code `1` and leaves all files untouched.
- **AC3:** Given a managed project containing an unrelated user file (or a pre-existing file not created by Thorondor) beside Thorondor's created files and matching Docker ownership, when I run `thorondor uninstall --keep-tool`, then Docker stops the stack (including `llama.cpp` and host overlays when present) and deletes its volumes, only Thorondor-created files are deleted (rejecting symlinks/path escapes), unrelated files remain intact, and the output confirms the managed files were removed and the `thorondor` command was kept.

#### `DSH-01` — See the whole setup at a glance (updated in `dashboard.md`)

As a person who runs Thorondor, I want one screen that shows how it is set up, so that I do not have to open the settings files.

- **AC1:** Given a configured project using `llamacpp` or `byo`, when I open the dashboard, then I see that mode and a table with four component rows: `searxng`, `crawl4ai`, `embedding`, and `reranker`.
- **AC2:** Given a small terminal of 80 columns and 24 lines, when I open the dashboard, then its heading still shows `Search Stack Configurator`.
- **AC3:** Given any project, when I open the dashboard, then the frame shows the name `thorondor` and a hint on how to navigate, and the two panels are titled `Actions` and `Stack`.

#### `MDL-03` — Move between the model choices with the arrow keys (updated in `models.md`; `MDL-01` retired)

As a person at a terminal, I want to reach every choice on the `Mode` screen with the arrow keys, so that I need no mouse.

- **AC1:** Given that the `Mode` screen has just opened, when I press `Down` and then `Up`, then focus moves from `BYO endpoints` to `llamacpp (GGUF)` and back to `BYO endpoints`, with no `bundled-models (TEI)` button present.

#### `SET-02` — Use a model server on this computer (updated in `settings.md`)

As a person who already runs model servers on this computer, I want to give their addresses as I know them, so that I do not have to learn how Docker reaches my computer.

- **AC1:** Given model servers at `localhost` or `127.0.0.1`, when Thorondor prepares the settings, then it writes `host.docker.internal` in their place and keeps the port.
- **AC2:** Given a BYO embedding or reranker endpoint rewritten to `host.docker.internal`, when Thorondor saves the settings, then it writes `docker-compose.host-endpoints.yml` granting `orchestrator` `extra_hosts: ["host.docker.internal:host-gateway"]` (with no `chunker` service).
- **AC3:** Given a host-local BYO endpoint (`host.docker.internal`), when Thorondor chooses its Docker Compose files, then `docker-compose.host-endpoints.yml` is included.
- **AC4:** Given remote BYO endpoints (not on `host.docker.internal`) or `llamacpp` mode, when Thorondor chooses its Docker Compose files, then it adds no host overlay.

#### `DEP-02` — Start with my own model servers (updated in `deploy.md`)

As a person who runs model servers on this computer, I want the deployment to use the additional Compose file that connects them, so that I do not have to name it myself.

- **AC1:** Given model servers at `localhost`, when Thorondor puts the Docker Compose command together, then it uses `.env`, `docker-compose.yml`, and `docker-compose.host-endpoints.yml`, and selects no model profile.

## Architectural & Behavioral Decisions

### 1. Stack Topology, Containers, Images, and Upgrade Contract

- **Base stack (`docker-compose.yml`, `thorondor_cli/assets/docker-compose.yml`)**: Three always-on services — `orchestrator`, `searxng`, and `crawl4ai`. Networks stay unchanged: `internal` (`internal: true`), `egress`, `crawl-control` (`internal: true`), `crawl-egress` (`gw_priority: 1` on `crawl4ai`, preserving ADR 0512–0516 and ADR 0518).
- **Named volume**: `thorondor-state` mounted at `/var/lib/thorondor` on `orchestrator` (and `thorondor` in production), holding `DISCOVERY_STATE_PATH` (`/var/lib/thorondor/discovery-state.sqlite3`). Replaces `thorondor-page-cache`.
- **llama.cpp overlay (`docker-compose.llamacpp.yml` and its CLI asset copy)**: Self-contained definition of `embedding` and `reranker` services under `profiles: ["llamacpp-models"]` with explicit `restart: unless-stopped` and `networks: [internal]` (no longer inheriting from retired `bundled-models` blocks in `docker-compose.yml`), overriding `EMBEDDING_ENDPOINT`, `EMBEDDING_MODEL`, `RERANKER_ENDPOINT`, `RERANKER_MODEL`, and `RERANKER_PATH` directly on `orchestrator`.
- **Production slice (`docker-compose.production.yml`)**: Three services — `thorondor`, `searxng`, `crawl4ai`. `thorondor` joins `thorondor-internal`, `thorondor-crawl-control`, and external `app-network` (`THORONDOR_APP_NETWORK`). Static check `scripts/check_compose_egress.py` verifies `--control-peer-service` joins at least one network not declared `internal: true` in Compose; because Compose YAML cannot inspect an external network's host attributes, `production-slice.md` and `troubleshooting.md` document the required host check (`docker network inspect "$THORONDOR_APP_NETWORK" --format '{{.Internal}}'` == `false` and container DNS resolution check).
- **Published first-party image**: Only `ghcr.io/feanorscodesl/thorondor-orchestrator` is built and published by `.github/workflows/publish-images.yml` (updating ADR 0801). `orchestrator/Dockerfile` copies only runtime modules (explicitly excluding `orchestrator/tests/`, `orchestrator/fakes.py`, and test fixtures via `.dockerignore` and selective `COPY` allowlist), and `scripts/check-release-guard.*` validates that excluded paths are not shipped.
- **Memory limit**: `ORCHESTRATOR_MEM_LIMIT` (`1536m` in `.env.example`, interpolated as `${ORCHESTRATOR_MEM_LIMIT:?}` in Compose so blank stops Compose) sets `mem_limit` on `orchestrator`/`thorondor` across all stacks (superseding ADR 0807 with ADR 0817).
- **Host overlay (`docker-compose.host-endpoints.yml`)**: Generated by `thorondor_cli/state.py` solely when `mode == "byo"` and `host_rewritten` is `True` (at least one of `EMBEDDING_ENDPOINT` or `RERANKER_ENDPOINT` resolves to `host.docker.internal`):
  ```yaml
  services:
    orchestrator:
      extra_hosts:
        - "host.docker.internal:host-gateway"
  ```
  Supersedes ADR 0702 with ADR 0716.
- **Managed-project upgrade & ownership contract**:
  - Preserve ADR 0701 (never silently overwrite existing files in a project folder).
  - `ensure_managed_project()` writes a JSON ownership manifest inside `.thorondor-managed` (`{"version": 2, "managed_files": [...]}`) recording only files created by Thorondor (`record_managed_file()` appends generated overlays, `.env.llamacpp`, and downloaded GGUFs).
  - `thorondor uninstall` validates `.thorondor-managed` ownership manifest and verifies Docker availability and Compose project working-directory ownership (`com.docker.compose.project.working_dir == root`) **before** running `docker compose down --volumes --remove-orphans`; aborts preserving all files on any ownership mismatch, legacy unmanifested marker, Docker unavailability, or non-zero shutdown; rejects symlinks/escaping paths during file cleanup and preserves unrelated or pre-existing files.
  - `thorondor_cli/state.py` detects incompatible legacy Compose files (referencing `chunker`, `egress-proxy`, or `bundled-models` / `THORONDOR_TEI_IMAGE`) and surfaces a `Manual repair` error issue in `thorondor doctor` and the dashboard pointing to `docs/specification/deployment/upgrades.md`.
- **Compose parity check (`scripts/check_compose_parity.py`)**: Parses `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` and enforces exact structural equality across all services, environment maps, networks, volumes, healthchecks, capabilities, tmpfs, and limits, with an explicit field-level allowlist for only three fields:
  1. `services.orchestrator`: checkout uses `build: {context: ., dockerfile: orchestrator/Dockerfile}` without `image`; packaged copy uses `image: "${THORONDOR_ORCHESTRATOR_IMAGE}"` without `build`.
  2. `services.crawl4ai`: checkout uses digest-pinned `image: unclecode/crawl4ai@sha256:...`; packaged copy uses `image: "${THORONDOR_CRAWL4AI_IMAGE}"`.
  3. `services.searxng.volumes`: checkout uses `./searxng:/etc/searxng`; packaged copy uses `${THORONDOR_SEARXNG_CONFIG_DIR}:/etc/searxng:ro`.

### 2. Core Contracts, Routes, and MCP Wire Behavior

- **Active REST routes**: `POST /v1/search`, `POST /search`, `POST /v1/fetch`, `POST /v1/map`, `POST /v1/crawl`, `GET /health`, `POST /mcp`, plus FastAPI OpenAPI routes. All `/v1/crawl/jobs*` routes are deleted.
- **Active MCP tools**: `web_search`, `web_fetch`, `web_map`, `web_crawl`. All four carry `ToolAnnotations(read_only_hint=True, open_world_hint=True)` (superseding ADR 0617 with ADR 0631).
- **Pre-1.0 contract cleanup & strict argument rejection (ADR 0604 updated)**:
  - `SearchRequest`, `FetchRequest`, and `SiteRequest` (inherited by `MapRequest`, `CrawlRequest`) set `extra="forbid"` in `ConfigDict` so retired or unknown REST keys return HTTP `422`.
  - `SearchRequest` & `web_search`: remove `decompose`. `SearchStats.sub_queries` holds `[req.query]`; `subquery_diagnostics` retains `max_length=1 + MAX_LATER_DISCOVERY_STEPS`.
  - `FetchRequest` & `web_fetch`: remove `structured_formats`, `extraction_schema`, `force_refresh`, `stale_while_revalidate`, `watch`; retain duplicate-capability rejection (`len(capabilities) == len(set(capabilities))`).
  - `FetchResult`: remove `structured`, `cache`, `change`, `diff`, `watch`. `FetchStats`: remove `cache_*`.
  - `CrawlRequest` & `web_crawl`: remove `structured_formats`, `extraction_schema`; retain duplicate-capability rejection.
  - `orchestrator/outcome_codes.py`: remove `CacheOutcomeCode` and `JobOutcomeCode`.
  - `thorondor_contracts.py`: remove `StructuredFormat`, `TargetLocator`, `TargetState`, `TargetWatch`, `MAX_TARGET_SELECTOR_CHARS`, `MAX_TARGET_TEXT_CHARS`; update tool descriptions and `.agents/skills/thorondor-web-search/SKILL.md`; update `orchestrator/tests/golden/search-response-schema.json` and `search-v1-compatibility-contract.json`.
- **Eliminating redundant application-level serialization & UTF-8 MCP encoding (ADR 0612 updated)**:
  - `orchestrator/app.py` (`_run_http_operation`): serializes `encoded = response.model_dump_json().encode("utf-8")` once, validates `len(encoded) <= max_response_bytes`, and returns `Response(content=encoded, media_type="application/json")` while declaring `response_model=...` on all five POST routes (`/v1/search`, `/search`, `/v1/fetch`, `/v1/map`, `/v1/crawl`) for OpenAPI schema fidelity.
  - `thorondor_mcp.py`: `_call_tool_result` encodes `TextContent.text` with `json.dumps(payload, ensure_ascii=False, separators=(",", ":"))` and `_serialized_size` measures `len(result.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8"))`.
  - `orchestrator/mcp_server.py`: `_bounded_response` drops the redundant `response.model_dump_json()` pass and returns `response.model_dump(mode="json")`; complete `CallToolResult` byte-budget enforcement runs in `wrap_mcp_tool` / `bounded_call_tool_result` (tests invoking tools validate through the wrapped MCP tool surface).
- **Single MCP transport factory and lifecycle owner (`BUG-09` + ADR 0600 + ADR 0802)**:
  - `orchestrator/settings.py` loads `mcp_allowed_hosts: tuple[str, ...]` and `mcp_allowed_origins: tuple[str, ...]` via a required non-empty CSV loader (preserving case and scheme/port patterns, raising `RuntimeError` if unset or blank).
  - `PipelineDeps` carries `mcp_allowed_hosts` and `mcp_allowed_origins` (populated from `Settings` in `build_deps_from_settings`, and explicitly passed in `fakes.deps(...)` for offline tests and `scripts/mcp_conformance_server.py`).
  - `orchestrator/mcp_server.py` deletes `DEFAULT_MCP_ALLOWED_HOSTS`, `DEFAULT_MCP_ALLOWED_ORIGINS`, and `_csv_env`, exposing `build_mcp_http_app(allowed_hosts, allowed_origins)` creating a fresh stateless Streamable HTTP app mounted at `/`.
  - `orchestrator/app.py` mounts a single ASGI dispatcher at `/mcp` whose active target is constructed and owned strictly by `app`'s `lifespan` (using `get_deps().mcp_allowed_hosts` and `get_deps().mcp_allowed_origins`), entering `session_manager.run()` on startup and clearing/closing cleanly on shutdown so repeated test lifespans work cleanly. Importing `orchestrator.app` and calling `GET /health` without env vars keeps working (ADR 0600), while container startup via `lifespan` fails fast on missing/blank `MCP_ALLOWED_*` (ADR 0802).
- **Pooled stdio MCP proxy (`thorondor_cli/mcp_proxy.py`)**: Reuses one `httpx.AsyncClient` across tool calls (passing per-request `timeout=_answer_timeout_s(route)` on each `client.stream(...)`), with deterministic shutdown via lifespan/cleanup hook on process exit.

### 3. In-Process Async Semantic Chunking, Bounded DP Memory & `cluster-semantic@2`

- **Package location**: `orchestrator/chunking/` (`__init__.py`, `base.py`, `strategies.py`, `recursive_splitter.py`, `embedding_client.py`, `cluster_semantic.py`, `service.py`). `semantic-chunking-service/` and `orchestrator/clients/chunker_client.py` are deleted (superseding ADR 0401, 0413–0417, 0423 with ADR 0425).
- **Async execution & memory-safe DP admission (ADR 0425)**:
  - `EmbeddingClient` runs directly on the orchestrator's `asyncio` event loop with one `httpx.AsyncClient` and process-wide `asyncio.Semaphore(embedding_concurrency)` (zero background thread or secondary event loop), keeping batching (`EMBEDDING_BATCH_SIZE`), per-text `asyncio.timeout(embedding_timeout_s)`, single retry on `502`/`503`/`504`/`TransportError` (ADR 0424), `X-Request-ID` forwarding (ADR 0620), URL credential redaction, and `aclose()` in `PipelineDeps.aclose()`.
  - `ClusterSemanticChunker.split_text_with_metadata` is `async`: it awaits `EmbeddingClient.embed(segments)` natively, and offloads CPU/memory-intensive NumPy similarity matrix + DP / greedy-semantic computation onto a dedicated single-worker `ThreadPoolExecutor(max_workers=1, thread_name_prefix="chunker-dp")` (shut down cleanly in `aclose()`). This guarantees **at most one** `N x N` float32 similarity matrix (~381 MiB at `10,000` segments) exists in RAM at any time—even across concurrent chunking slots or cancelled caller waits—making `ORCHESTRATOR_MEM_LIMIT=1536m` safe with >1 GiB headroom.
  - `InProcessSemanticChunker` implements `SemanticChunker` (`CHUNK_CONCURRENCY`, `CHUNK_TIMEOUT_S`, 200,000-char shortening, `pages_shortened`, `pages_unchunked`, `ChunkerUnavailable`, exact span verification, `document_id`/`evidence_id`, `section_heading`).
- **Shared Unicode/CJK tokenizer & `cluster-semantic@2` (ADR 0408 → ADR 0426)**:
  - `orchestrator/text_tokens.py` provides:
    - `iter_token_spans(text: str)` and `count_tokens(text: str)`: operates on raw unmodified `text` (preserving verbatim offsets), matching each single CJK/Kana/Hangul code point (`\u4e00-\u9fff`, `\u3400-\u4dbf`, `\uf900-\ufaff`, `\u3040-\u309f`, `\u30a0-\u30ff`, `\u31f0-\u31ff`, `\uac00-\ud7af`, `\u1100-\u11ff`, `\uff66-\uff9f`) OR a maximal contiguous run of non-whitespace non-CJK characters. Identical to `re.finditer(r"\S+", text)` on ASCII/Latin/Cyrillic/Arabic space-separated text.
    - `lexical_terms(text: str) -> set[str]`: partitions raw text into CJK/Kana/Hangul runs vs non-CJK runs **before** normalization. Non-CJK runs apply NFKD + combining-mark stripping + `casefold()`, emitting alphanumeric tokens with `len > 1`. CJK/Kana/Hangul runs apply NFC + `casefold()` (never decomposing Hangul syllables or voiced Japanese kana `が`/`ぱ`), emitting both single-character unigrams and overlapping 2-character bigrams so single-character CJK queries match inside multi-character runs while multi-character queries prefer exact bigram matches. Used by both `orchestrator/selection.py` and `orchestrator/prefilter.py`.
  - `cluster-semantic@2` (`max_chunk_tokens=400`, `min_chunk_tokens=50`, `initial_segment_tokens=50`, `count_tokens`, and CJK sentence/clause separators `["。", "！", "？", "；", "、", "，"]` inserted before `" "` and `""`) is the **sole production strategy** registered in `orchestrator/chunking/strategies.py`; `orchestrator/settings.py` validates `CHUNKER_DEFAULT_STRATEGY_VERSION == "cluster-semantic@2"` (or membership in the production registry) at startup. Legacy `cluster-semantic@1` whitespace counting (`count_whitespace_tokens`), legacy separators, and `cluster_semantic@1*.json` golden fixtures are retained exclusively for offline historical parity tests.
  - `orchestrator/assembly.py` (`_truncate_to_budget`, `truncate_to_char_count`) and `orchestrator/fakes.py` (`FakeChunker`) switch to `iter_token_spans` / `count_tokens` in `T5` alongside the in-process chunker so producer and consumer token counts always match identically.
  - `scripts/gen_cluster_semantic_golden.py` targets `orchestrator.chunking` and maintains reviewed golden files under `orchestrator/tests/golden/` (`cluster_semantic@2.json`, `cluster_semantic@2-mixed-topics.json`, `cluster_semantic@2-cjk.json`, plus preserved `cluster_semantic@1*.json`).

### 4. Reranker, Site Crawl, URL Safety, and Discovery Hardening

- **Reranker (`orchestrator/clients/reranker_client.py`, `orchestrator/pipeline.py`, `orchestrator/observability.py`)**:
  - Separate `RERANKER_TIMEOUT_S` (`30`, per HTTP batch) from `RERANKER_STAGE_TIMEOUT_S` (`45`, whole stage; validated `reranker_stage_timeout_s >= reranker_timeout_s`, fitting within `SEARCH_ROUTE_DEADLINE_S=150`: `30 + 25 + 45 + 45 = 145 <= 150`).
  - `RerankerClient` sets `enforces_stage_deadline = True` and enforces one authoritative monotonic stage deadline (`ends_at = loop.time() + stage_timeout_s`) via `async with asyncio.timeout_at(min(ends_at, loop.time() + self.timeout_s)):` around each complete batch POST + read + parse. `asyncio.CancelledError` propagates immediately. On `TimeoutError` or batch error, increment `batches_failed` and emit a structured warning (`reranker_batch_failed`, with `batch_index` and `reason` added to `JsonFormatter` allowlist in `orchestrator/observability.py`, ADR 0621). When `loop.time() >= ends_at`, stop launching further batches; if >= 1 batch succeeded, return completed scores plus floor-scored remainder (`floor_filled=True`, ADR 0121); if 0 batches succeeded, raise `RerankerUnavailable` with exact `RerankerTelemetry`.
  - In `orchestrator/pipeline.py` (`_rerank_chunks`), call `deps.reranker.rerank(...)` directly when `getattr(deps.reranker, "enforces_stage_deadline", False)` is `True` (no competing outer `asyncio.timeout`), keeping the outer `asyncio.timeout(deps.resource_policy.rerank_stage_deadline_s)` for custom/fake `Reranker` implementations.
  - `_parse_payload` validates a finite non-boolean numeric score (`"score"`, `"relevance_score"`, or `"rank_score"`) on **every** item before any index-bounds or duplicate-index skip; missing/invalid scores reject the batch instead of defaulting to `0.0`.
- **Crawl4AI & Concurrent Site Crawl (`orchestrator/clients/crawl4ai_client.py`, `orchestrator/types.py`, `orchestrator/crawl_policy.py`, `orchestrator/site_pipeline.py`, `orchestrator/politeness.py`)**:
  - Delete dead `_page_from_payload`, `_page_from_item`, `_result_items` from `crawl4ai_client.py` and migrate the 21 unit tests in `test_crawl4ai_client.py` to public/async outcome extraction (`fetch` / `_outcome_from_payload`).
  - Add `check_robots_txt: bool | None = None` to `FetchOptions`; `_crawl_payload` uses `options.check_robots_txt` when not `None`, else `is_site_crawler and self.respect_robots_txt`. `_robots_for` passes `FetchOptions(identity=FetchIdentity.SITE_CRAWLER, check_robots_txt=False)` so `/robots.txt` skips Crawl4AI's own robots check while keeping `SITE_CRAWLER` user-agent identity.
  - Add `crawl_concurrency: int` to `ResourcePolicy` (wired from `Settings` and `fakes.deps`).
  - Coordinate host politeness with dispatch capacity: `Crawl4aiExtractor` accepts an optional async `before_dispatch` callback (or site fetches acquire crawl concurrency slots before executing `site_politeness.wait(...)`, rechecking `_next_allowed` right before dispatch so queued requests never burn pacing slots prematurely or bypass concurrent `403`/`429` cooldowns).
  - Update `CrawlFrontier` to distinguish `in_flight` records from `queued` records, serialize final-URL redirect deduplication cleanly without clobbering active workers, support `cancel_queued(reason="page_limit_reached")`, and execute `_crawl_pages` with bounded concurrency up to `min(deps.resource_policy.crawl_concurrency, remaining_page_budget)`: page-attempt slots are reserved synchronously before launching each task so `max_pages` is never exceeded, results and discovered links are committed deterministically, and excess queued links are marked `cancelled` with `"page_limit_reached"`.
- **Isolated bounded DNS timeout (`orchestrator/url_safety.py`, ADR 0504, ADR 0519)**:
  - `UrlSafetyPolicy` gains `dns_lookup_timeout_s: float` (validated finite and `> 0`, loaded from `DNS_LOOKUP_TIMEOUT_S=5`).
  - `is_safe_crawl_url_async` uses a dedicated module-level `ThreadPoolExecutor(max_workers=MAX_URL_SAFETY_CONCURRENCY, thread_name_prefix="url-safety-dns")` paired with an `asyncio.Semaphore(MAX_URL_SAFETY_CONCURRENCY)` whose permit is released ONLY when the underlying thread future completes (never on caller timeout), acquiring the permit and awaiting the lookup under one `dns_lookup_timeout_s` deadline and failing closed (`False`) on timeout or pool saturation.
- **Discovery schedule & SearXNG `/config` cache (`orchestrator/source_schedule.py`, `orchestrator/clients/searxng_client.py`, `orchestrator/discovery_stage.py`, `orchestrator/discovery_check.py`)**:
  - `SourceSchedule` tracks `_initialized_file: tuple[int, int] | None = None` (`(st_dev, st_ino)`), running `CREATE TABLE IF NOT EXISTS` and `PRAGMA quick_check(1)` only when opening an uninitialized or replaced file, publishing `_initialized_file` only after both succeed, and clearing it before corruption recovery or on any error.
  - `Reservation` adds `waited: bool = False` (set `True` whenever `reserve()` slept/retried).
  - `DiscoverySchedule.release(reservation, failures, *, sent: bool = True)`: when `sent=False` (abandoned reservation in `_give_back` or pre-dispatch release in `_reserve_listed_sources`), refunds `period_requests = max(0, state.period_requests - 1)` within the active allowance period while preserving existing `pause_ends_at` semantics (keeping `test_source_reserved_for_a_cancelled_caller_is_free_after_its_pause` intact).
  - `SearxngDiscovery` caches successful parsed `/config` `time_range_support` maps for `config_cache_ttl_s` (`SEARXNG_CONFIG_CACHE_TTL_S=5`, finite `float >= 0`, `0` disables caching) using `asyncio.get_running_loop().time()`. `known_sources(names, freshness=None, *, refresh=False)` supports `refresh=True`; `_reserve_listed_sources` skips the duplicate post-reservation `/config` request when `reservation.waited` is `False` and cache is valid, and forces `refresh=True` whenever `reservation.waited` is `True`. Pass `config_cache_ttl_s` in `orchestrator/discovery_check.py` too.

### 5. Environment Variable Contract & Delta (ADR 0802)

- **Configuration scope boundaries**:
  - **Server (`orchestrator/settings.py`)**: 100% explicit, zero fallback defaults in code, fail-fast on missing, blank (for non-optional keys), out-of-range, or non-finite (`NaN`/`Inf`) numeric values. Optional credentials/lists (`SEARXNG_API_KEY`, `CRAWL4AI_API_KEY`, `RERANKER_API_KEY`, `EMBEDDING_API_KEY`, `DOMAIN_BLOCKLIST`, `DOMAIN_ALLOWLIST`) remain explicitly required keys that may be blank.
  - **Compose-only keys**: zero fallback defaults in YAML (`${NAME:-...}` forbidden); `ORCHESTRATOR_MEM_LIMIT` uses `${ORCHESTRATOR_MEM_LIMIT:?}` so blank fails Compose immediately.
  - **Standalone CLI / stdio relay (`thorondor`, `thorondor-mcp`)**: documented client-side ergonomics exception in ADR 0802 so IDE MCP configurations only need `THORONDOR_BASE_URL` when overriding `http://localhost:8080`.
- **Exact key delta on `.env.example`** (`142` baseline → `99` final assigned keys):
  - **Added (4 genuinely new keys)**: `ORCHESTRATOR_MEM_LIMIT=1536m` (Compose-only), `RERANKER_STAGE_TIMEOUT_S=45` (`>= RERANKER_TIMEOUT_S`), `DNS_LOOKUP_TIMEOUT_S=5` (`> 0`), `SEARXNG_CONFIG_CACHE_TTL_S=5` (`>= 0`).
  - **Promoted to strict validation (2 existing keys)**: `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS` (moved into `orchestrator/settings.py` with zero code defaults and added to `thorondor_cli/assets/docker-compose.yml`).
  - **Moved from `chunker` to `orchestrator`/`thorondor` (9 existing keys)**: `CHUNKER_DEFAULT_STRATEGY_VERSION` (default updated to `cluster-semantic@2`, validated at startup), `CHUNKER_MAX_SEGMENTS_DP`, `REWARD_CACHE_MAX_SIZE`, `EMBEDDING_ENDPOINT` (`http://embedding:8080`), `EMBEDDING_MODEL` (`bge-m3`), `EMBEDDING_API_KEY`, `EMBEDDING_BATCH_SIZE`, `EMBEDDING_CONCURRENCY`, `EMBEDDING_TIMEOUT_S`.
  - **Updated defaults aligned with `llama.cpp`**: `RERANKER_ENDPOINT=http://reranker:8080`, `RERANKER_MODEL=bge-reranker-v2-m3`, `RERANKER_PATH=/reranking`, `CHUNKER_DEFAULT_STRATEGY_VERSION=cluster-semantic@2`.
  - **Tightened validation**: `DEFAULT_TOKEN_BUDGET` validated `1 <= value <= 16000`; all float keys validated `math.isfinite`.
  - **Removed (47 keys)**: Crawl jobs (13), Page cache & diffs (9), LLM planner/subqueries (4), `MARKDOWN_EXTRACTOR` (1), Standalone chunker (5: `CHUNKER_URL`, `CHUNKER_API_KEY`, `CHUNKER_LOG_LEVEL`, `CHUNKER_MEM_LIMIT`, `THORONDOR_CHUNKER_IMAGE`), Retained egress proxy (12: `THORONDOR_EGRESS_PROXY_IMAGE`, 11 `PROXY_*`), Retired TEI profile (3: `THORONDOR_TEI_IMAGE`, `EMBEDDING_MODEL_REVISION`, `RERANKER_MODEL_REVISION`).

### 6. ADR Lifecycle Plan (Monotonic Delivery Order)

Per [Documentation governance](../../docs/DOCUMENTATION_GOVERNANCE.md#principles), every ADR update lands in the same ticket as the code change, numbers are assigned monotonically in delivery order, and deleted numbers are never reused:

- **Deleted**:
  - `T1`: `0108`, `0109`, `0210`–`0234`, `0300`, `0301`, `0303`–`0311`, `0617`
  - `T5`: `0401`, `0408`, `0413`, `0414`, `0415`, `0416`, `0417`, `0423`, `0702`, `0807`
  - `T9`: `0107`, `0517`, `0804`
- **Added (strictly monotonic per wave)**:
  - `T1` (Wave 1): `0631-web-fetch-is-annotated-as-read-only.md` (supersedes `0617`)
  - `T5` (Wave 3): `0425-chunking-runs-in-process-asynchronously.md` (supersedes `0401`, `0413`–`0417`, `0423`), `0426-tokens-count-unicode-words-and-cjk-characters.md` (supersedes `0408`), `0716-generated-overlay-for-host-local-model-servers.md` (supersedes `0702`), `0817-orchestrator-has-a-memory-limit.md` (supersedes `0807`)
  - `T8` (Wave 4): `0519-dns-lookups-have-an-explicit-timeout.md`
  - `T9` (Wave 5): `0818-llamacpp-is-the-sole-bundled-model-profile.md` (supersedes `0804`)
- **Updated in place**:
  - `T1`: `0116`, `0120`, `0238`, `0239`, `0604`, `0623`
  - `T2`: `0711`
  - `T5`: `0122`, `0123`, `0135`, `0140`, `0402`, `0409`, `0600`, `0620`, `0801`, `0808`, `0812`
  - `T6`: `0612`, `0613`, `0802`
  - `T7`: `0121`, `0621`
  - `T9`: `0501`, `0512`, `0703`, `0800`, `0801`, `0803`, `0809`, `0814`

## Story Verification Matrix

Every row's automated verification includes `python scripts/docs/check_knowledge_base.py` exiting `0`. Run full-stack live E2E checks sequentially under `COMPOSE_PROJECT_NAME=thorondor-verify`, restore any stopped dependency afterward, keep total live web searches per verification session at or below 10 per [verify.md](../../docs/agents/verify.md#human-gated-full-sweeps), and tear down the isolated stack last.

| Story ID | Automated Tests (Happy Path + Edge Cases) | Live User-Perspective E2E Check |
| --- | --- | --- |
| `US-01` | Happy path: FastAPI `TestClient` and MCP tests prove `POST /v1/search`, `POST /search`, `POST /v1/fetch`, `POST /v1/map`, `POST /v1/crawl`, and all four MCP tools return clean `v1` envelopes matching updated golden schemas without crawl-job, cache, diff, watch, structured, or planner fields; search executes `[req.query]` directly and fetch creates no SQLite file. Edge/failure: all `/v1/crawl/jobs*` routes return `404`; sending each removed argument (`decompose`, `structured_formats`, `extraction_schema`, `force_refresh`, `stale_while_revalidate`, `watch`) returns HTTP `422` on REST and an argument error on both MCP transports; duplicate `capabilities` returns `422`; `test_rest_mcp_parity_over_fake_dependency_cases`, `test_proxy_tool_descriptors_match_orchestrator`, and `python scripts/docs/check_knowledge_base.py` exit `0`. | Start `python scripts/mcp_conformance_server.py --port 18091`; verify `POST /v1/search`, `POST /search`, `POST /v1/fetch`, `POST /v1/map`, `POST /v1/crawl` omit removed fields, `POST /v1/fetch` with `force_refresh: true` returns `422`, and `POST /v1/crawl/jobs` returns `404`; run `python scripts/run_mcp_conformance.py --output-dir <temp-dir>` confirming clean conformance evaluation (`clean: true`). |
| `US-02` | Happy path: `orchestrator/tests/test_mcp.py` and `thorondor_cli/tests/test_mcp_proxy.py` assert `tools/list` reports `readOnlyHint: true` and `openWorldHint: true` for all four tools (`web_search`, `web_fetch`, `web_map`, `web_crawl`). Edge/failure: descriptor parity test fails if `orchestrator/mcp_server.py` and `thorondor_cli/mcp_proxy.py` annotations diverge; `python scripts/docs/check_knowledge_base.py` exits `0`. | Against `python scripts/mcp_conformance_server.py --port 18091` (over `/mcp` HTTP and `thorondor-mcp` stdio), call `tools/list` and confirm all four tools report `readOnlyHint: true` and `openWorldHint: true`. |
| `US-03` | Happy path: `orchestrator/tests/test_chunk_stage.py`, `test_cluster_semantic.py`, `test_embedding_client.py`, `test_chunking_service.py`, and `test_chunking_parity.py` prove in-process async chunking produces exact verbatim spans, `document_id`, `evidence_id`, `section_heading`, matches golden files, shares `EMBEDDING_CONCURRENCY` across concurrent pages, and serializes DP matrix computation to max 1 active worker even under caller timeouts. Edge/failure: unreachable/500/timed-out embedding server falls back to `cluster-semantic-greedy-token` with `embedding_degraded=True` and intact exact slices; segment count > `CHUNKER_MAX_SEGMENTS_DP` skips matrix allocation (`cluster-semantic-greedy-semantic`); texts > 200,000 chars increment `pages_shortened`; per-page failure skips only that page; `python scripts/docs/check_knowledge_base.py` exits `0`. | Start isolated `thorondor-verify` llama.cpp stack; verify `docker compose ps` has no `chunker` container. Run a live search (or controlled multi-segment page fetch/search fixture through the orchestrator with >50 tokens so embeddings execute) verifying `stats.embedding_degraded: false` and semantic chunk strategy; then stop the `embedding` container, run one search confirming `stats.embedding_degraded: true` and `stats.chunk_strategy: "cluster-semantic-greedy-token"`, and restart `embedding`. |
| `US-04` | Happy path: `test_text_tokens.py`, `test_selection.py`, `test_prefilter.py`, `test_chunking_parity.py`, and `test_assembly.py` prove Chinese, Japanese (including voiced kana), Korean (composed/decomposed Hangul), Cyrillic, Arabic, accented-Latin, and 1-char CJK queries rank matching candidates above unrelated equal-score candidates (with >50 candidates for prefilter), `cluster-semantic@2` matches `cluster_semantic@2-cjk.json`, and `_truncate_to_budget` preserves exact verbatim spans and `evidence_id` on CJK passages. Edge/failure: mixed Latin+CJK, empty/whitespace text, and `token_budget=1` satisfy `count_tokens(text) == chunk.token_count`; `cluster-semantic@1` is rejected by production settings loader while passing historical offline parity tests; `python scripts/docs/check_knowledge_base.py` exits `0`. | Against `thorondor-verify` (and/or a local orchestrator against a controlled multi-paragraph CJK test page with `include_raw_markdown: true` and `token_budget: 150`), verify non-empty verbatim passages with `stats.tokens_returned <= 150` and `raw_markdown[0].cleaned_markdown[start_index:end_index] == passage.text`. |
| `US-05` | Happy path: `orchestrator/tests/test_mcp.py`, `test_mcp_wire.py`, `test_app_rest.py`, and `thorondor_cli/tests/test_mcp_proxy_wire.py` prove CJK/accented tool responses emit literal UTF-8 in `content[0].text` (no `\uXXXX` escaping) and REST routes (`/v1/search`, `/search`, `/v1/fetch`, `/v1/map`, `/v1/crawl`) serialize once and match OpenAPI schemas. Edge/failure: full MCP `CallToolResult` at exact `MAX_RESPONSE_BODY_BYTES` succeeds and at `+1` byte returns `response_body_too_large`; non-ASCII payload near the limit succeeds where `\uXXXX` escaping would overflow; `python scripts/docs/check_knowledge_base.py` exits `0`. | Against `python scripts/mcp_conformance_server.py --port 18091` seeded or queried with guaranteed non-ASCII text, inspect raw bytes from both `POST /mcp` and `thorondor-mcp` stdio confirming literal UTF-8 characters (no `\uXXXX`) and valid `structuredContent`. |
| `US-06` | Happy path: `orchestrator/tests/test_settings.py` loads all six shipped env template combinations cleanly, validates all required/optional/new keys and finite floats, and asserts every orchestrator key is forwarded by all three Compose files. Edge/failure: missing/blank required key (including `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS`, `RERANKER_STAGE_TIMEOUT_S`, `DNS_LOOKUP_TIMEOUT_S`, `SEARXNG_CONFIG_CACHE_TTL_S`, unknown `CHUNKER_DEFAULT_STRATEGY_VERSION`), `DEFAULT_TOKEN_BUDGET` `0`/`-1`/`16001`, `RERANKER_STAGE_TIMEOUT_S < RERANKER_TIMEOUT_S`, or `NaN`/`inf` float raises `RuntimeError`; blank `ORCHESTRATOR_MEM_LIMIT` fails `docker compose config`; importing `orchestrator.app` and calling `GET /health` works without env vars while lifespan startup fails fast; `python scripts/docs/check_knowledge_base.py` exits `0`. | Start `uvicorn orchestrator.app:app` (triggering real lifespan) with `MCP_ALLOWED_HOSTS` unset and once with `DEFAULT_TOKEN_BUDGET=0`, confirming immediate non-zero exit naming the key; run `docker compose` with blank `ORCHESTRATOR_MEM_LIMIT=""` confirming Compose fails; start managed Compose with custom `MCP_ALLOWED_HOSTS` and verify `/mcp` accepts the configured host and rejects an unlisted `Host` header. |
| `US-07` | Happy path: `orchestrator/tests/test_reranker_client.py` and `test_pipeline.py` prove `RerankerClient` running through `run_search` completes multi-batch reranking within `RERANKER_STAGE_TIMEOUT_S` and preserves batch 1 real scores (`reranked=True`, `reranker_floor_filled=True`, `reranker_batches_failed=1`) when batch 2 hangs past the stage deadline. Edge/failure: timeout before batch 1 completes triggers position fallback (`reranked=False`) with exact batch counts; caller cancellation propagates without waiting; scoreless/`null`/`bool`/`NaN`/`Inf` item (even with out-of-range/duplicate index) rejects the batch instead of scoring `0.0`; failed/timed-out batches emit valid JSON `reranker_batch_failed` warning logs including `batch_index` and `reason` with no raw query text; `python scripts/docs/check_knowledge_base.py` exits `0`. | Run a local orchestrator pointed at a controlled two-batch stub reranker where batch 1 returns real scores and batch 2 sleeps past `RERANKER_STAGE_TIMEOUT_S`: call `POST /v1/search` and verify `stats.reranked: true`, `stats.reranker_floor_filled: true`, `stats.reranker_batches_failed: 1`, and a `reranker_batch_failed` JSON log line; also run one search on `thorondor-verify` verifying `stats.reranked: true` and `stats.reranker_batches_failed: 0`. |
| `US-08` | Happy path: `orchestrator/tests/test_site_pipeline.py`, `test_robots_policy.py`, `test_crawl4ai_client.py`, `test_request_identity.py`, and `test_politeness.py` prove `/robots.txt` sends `check_robots_txt=False` with `SITE_CRAWLER` user agent while regular pages honor `CRAWL_RESPECT_ROBOTS_TXT`, and multi-page crawls run concurrently with deterministic ordering and host politeness enforced at dispatch time. Edge/failure: reverse completion order, duplicate final-URL redirects, failed page attempts, robots refusals, `max_pages=1`, and concurrent `403`/`429` cooldowns never exceed `max_pages` and mark excess queued records `cancelled` with `page_limit_reached`; `python scripts/docs/check_knowledge_base.py` exits `0`. | Run a local orchestrator (or `thorondor-verify`) against a controlled multi-page HTTP stub or Crawl4AI inspection verifying `/robots.txt` payload has `check_robots_txt: false`, regular page payload has `check_robots_txt: true`, concurrent requests overlap without exceeding `max_pages`, and `POST /v1/crawl` returns bounded `results` while `POST /v1/map` returns `urls` only. |
| `US-09` | Happy path: `orchestrator/tests/test_url_safety_async.py` proves valid hosts resolve cleanly on the dedicated DNS executor within `DNS_LOOKUP_TIMEOUT_S`. Edge/failure: stalled `getaddrinfo` exceeding `DNS_LOOKUP_TIMEOUT_S` returns `False`; saturating the DNS executor with repeated stalled lookups fails closed while concurrent SQLite/default-executor tasks still complete promptly; `python scripts/docs/check_knowledge_base.py` exits `0`. | Start a local orchestrator with `DNS_LOOKUP_TIMEOUT_S=0.5` and an injected slow resolver stub (or blackhole test), send `POST /v1/fetch` verifying `unsafe_target` returns within ~0.5 s while `/health` stays immediately responsive. |
| `US-10` | Happy path: `test_source_schedule.py`, `test_discovery_stage.py`, and `test_searxng_client.py` prove `PRAGMA quick_check(1)` runs once per opened SQLite file across repeated polls, abandoned reservations (`sent=False`) refund `period_requests` while retaining pause, and immediate reservations hit cached `/config` within `SEARXNG_CONFIG_CACHE_TTL_S` (exact upstream `/config` count verified). Edge/failure: corrupt/replaced SQLite file resets initialization and recovers cleanly; dispatched no-answer request (`sent=True, failures=None`) retains allowance and pause; waited reservation (`waited=True`) refreshes `/config` so an engine removed during the wait is excluded; `SEARXNG_CONFIG_CACHE_TTL_S=0` disables caching; non-200 `/config` is never cached; `python scripts/docs/check_knowledge_base.py` exits `0`. | Run a local orchestrator against a counting stub SearXNG server for two consecutive searches within `SEARXNG_CONFIG_CACHE_TTL_S` and one search after TTL expiry, verifying exact `/config` hit counts (1 hit for immediate pair, 1 refresh after expiry) and verifying `discovery-state.sqlite3` persists across restarts. |
| `US-11` | Happy path: `thorondor_cli/tests/test_mcp_proxy.py` and `test_mcp_proxy_wire.py` prove consecutive `web_search`/`web_fetch`/`web_map`/`web_crawl` calls reuse one shared `httpx.AsyncClient` instance with per-route timeout override and close it cleanly on exit. Edge/failure: unreachable backend returns `thorondor_unreachable` and subsequent calls recover on the same client once backend returns; `python scripts/docs/check_knowledge_base.py` exits `0`. | Start `python scripts/mcp_conformance_server.py --port 18091`, drive `thorondor-mcp` over stdio for three sequential tool calls, verify all three succeed on one process lifecycle and exit cleanly with code `0`. |
| `US-12` | Happy path: base, `llamacpp-models`, and production `docker compose config -q` succeed with 3 base services (`orchestrator`, `searxng`, `crawl4ai`), volume `thorondor-state`, no `egress-proxy`, no `chunker`, no `bundled-models`, no `searxng/limiter.toml`; `check_requirement_locks.py`, `test_propose_updates.py`, `test_mcp_conformance_profile.py`, `test_dockerfile_hygiene.py`, and legacy-project detection tests in `test_tui_state.py` pass. Edge/failure: `thorondor doctor` exits `1` with a `Manual repair` issue when pointed at an older Compose file mentioning `chunker`/`egress-proxy`/`bundled-models` without modifying files; `publish-images.yml` matrix lists only `thorondor-orchestrator`; `python scripts/docs/check_knowledge_base.py` exits `0`. | Build `docker build -f orchestrator/Dockerfile -t thorondor-verify-img .` and verify inside the container that `orchestrator/tests`, `orchestrator/fakes.py`, and `orchestrator/mcp_conformance_profile.py` do not exist while `import orchestrator.app` succeeds; verify `docker compose ps` on `thorondor-verify` shows 5 containers (`orchestrator`, `searxng`, `crawl4ai`, `embedding`, `reranker`); point `thorondor --project-dir <legacy-dir> doctor` at a temp legacy folder and confirm it reports the upgrade issue without editing files. |
| `US-13` | Happy path: `scripts/check-release-guard.ps1` and `bash scripts/check-release-guard.sh` pass, including `scripts/check_compose_parity.py` and `scripts/check_compose_egress.py`; `git ls-files -s scripts/smoke.sh` is `100755`; scripted tests exercise both Bash and PowerShell smoke scripts at `chunks_produced` = 49, 50, and 51 plus Compose parity negative cases (env/network/volume/healthcheck/privilege drift) and egress negative case (all-internal control peer). Edge/failure: drift between `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` fails both release guards; `chunks_produced == 50` passes without prefilter reduction while `51` requires reduction; `python scripts/docs/check_knowledge_base.py` exits `0`. | Under `COMPOSE_PROJECT_NAME=thorondor-verify`, run `.\scripts\deploy-llamacpp.ps1` end-to-end (confirming `./models/` download target, `/health` `ok`, and passing smoke search), run `bash scripts/smoke.sh` (with `PROFILE=llamacpp-models` and both default and `INVESTIGATION=true` modes) against the running stack, run both `.\scripts\check-release-guard.ps1` and `bash scripts/check-release-guard.sh`, and tear down with `docker compose ... down`. |
| `PRJ-05` | Happy path: `thorondor_cli/tests/test_app_cli.py` and `test_project.py` prove `uninstall(keep_tool=True)` validates the `.thorondor-managed` ownership manifest and Docker working-dir ownership, runs `docker compose ... down --volumes --remove-orphans` (including `llama.cpp`/host overlays when present), deletes only manifest-owned files, preserves unrelated and pre-existing files, prints confirmation that project files were removed and `thorondor` was kept, and exits `0`. Edge/failure: unmanaged directory, legacy marker without manifest, symlink escape, mismatched active Docker Compose working directory, Docker unavailable, or non-zero `docker compose down` each abort with exit `1` without deleting any file; `python scripts/docs/check_knowledge_base.py` exits `0`. | With `THORONDOR_HOME` set to a temp dir and `COMPOSE_PROJECT_NAME=thorondor-verify-uninstall`, initialize via `thorondor doctor`, deploy/start a disposable managed stack (or container from that folder), add an unrelated `notes.txt`, run `thorondor uninstall --keep-tool`, and verify containers/volumes are removed, managed files are deleted, `notes.txt` survives, and confirmation text prints; also run `thorondor --project-dir . uninstall --keep-tool` on the checkout verifying exit `1` without touching Docker. |
| `DSH-01` | Happy path: `thorondor_cli/tests/test_tui_dashboard.py` proves Textual dashboard displays active mode (`llamacpp` or `byo`), exact four component rows (`searxng`, `crawl4ai`, `embedding`, `reranker`), `Search Stack Configurator` at `80x24`, `thorondor` title, navigation hint, and `Actions`/`Stack` panels. Edge/failure: missing `.env` and missing GGUF files continue to report issues (`DSH-02`); `python scripts/docs/check_knowledge_base.py` exits `0`. | With `THORONDOR_HOME` set to a temp dir, launch `thorondor` (or Textual pilot snapshot) and inspect the rendered dashboard confirming active mode, four component rows (`searxng`, `crawl4ai`, `embedding`, `reranker`), and frame/heading labels; confirm `thorondor doctor` output aligns. |
| `MDL-03` | Happy path: `thorondor_cli/tests/test_tui_forms.py` and `test_tui_state.py` prove `ModelModeScreen` renders only `BYO endpoints` and `llamacpp (GGUF)` (no `bundled-models (TEI)` button), `Down`/`Up` arrow keys toggle focus cleanly between them, and `Mode` accepts only `byo` and `llamacpp`. Edge/failure: selecting `llamacpp` without GGUF files triggers download before saving and never writes half-valid `.env` (`MDL-02`); `python scripts/docs/check_knowledge_base.py` exits `0`. | With `THORONDOR_HOME` set to a temp dir, open `thorondor` → `Mode` screen (verified interactively or via Textual test driver), press `Down` then `Up`, and confirm focus moves between `BYO endpoints` and `llamacpp (GGUF)` with no TEI option present. |
| `SET-02` | Happy path: `thorondor_cli/tests/test_tui_state.py` proves saving `localhost`/`127.0.0.1` BYO endpoints rewrites to `host.docker.internal` and writes `docker-compose.host-endpoints.yml` with `orchestrator.extra_hosts` only (no `chunker`). Edge/failure: remote BYO endpoints (not `host.docker.internal`) and `llamacpp` mode set `overlay_needed=False` and include no overlay; generated overlay passes `scripts/check_compose_egress.py`; `python scripts/docs/check_knowledge_base.py` exits `0`. | With `THORONDOR_HOME` set to a temp dir, save a `http://localhost:11434` endpoint through the configurator (`persist_env_changes` / `Endpoints` screen), inspect generated `$THORONDOR_HOME/docker-compose.host-endpoints.yml`, and run `docker compose --env-file .env -f docker-compose.yml -f docker-compose.host-endpoints.yml config --format json` verifying `services.orchestrator.extra_hosts` contains `host.docker.internal:host-gateway` and no `chunker` service exists. |
| `DEP-02` | Happy path: `thorondor_cli/tests/test_deploy.py` proves `compose_plan` / `compose_args` for a host-local BYO project includes `.env`, `docker-compose.yml`, and `docker-compose.host-endpoints.yml` with no `--profile`. Edge/failure: remote BYO omits `docker-compose.host-endpoints.yml`; missing generated overlay fails deploy with actionable `DeployError`; `python scripts/docs/check_knowledge_base.py` exits `0`. | With the temp `THORONDOR_HOME` saved in `SET-02`, open `thorondor` → `Validate` (or `thorondor doctor`) and verify the rendered Compose command includes `-f docker-compose.yml -f docker-compose.host-endpoints.yml` with no `--profile`. |

## Out of Scope

- **Hidden code defaults or magic values in server/Compose config**: ADR 0802 remains strictly enforced for `orchestrator/settings.py` and all Compose files.
- **Repairing `bundled-models` (TEI) support**: The TEI profile is retired rather than patched.
- **Standalone `POST /chunk` HTTP service**: External chunking callers are not supported once chunking moves in-process inside `orchestrator`.
- **Backwards compatibility for removed features**: Removed subsystems (crawl jobs, page cache/diff/watch, structured/schema extraction, LLM planner, `ssrf-proxy`, `searxng/limiter.toml`) are deleted cleanly in place on `/v1` without `/v2` routes or compatibility stubs.
- **Automated silent migration of existing managed projects**: Older `~/.thorondor` folders are detected and guided to an explicit upgrade procedure; Thorondor never overwrites existing user files silently (ADR 0701).
- **Changes to `scripts/update-searxng.sh`**: Left untouched (ADR 0815).
- **Direct target-site HTTP fetching from `orchestrator`**: Crawl4AI remains the sole target-egress plane (ADR 0200, ADR 0239).
- **Unrelated rows in `plans/documentation-findings/investigation.md`**: Remaining TUI, envfile, harness, and minor edge-case items outside this specification stay for a separate `/triage` pass afterward.
- **Authentication, accounts, schedules, webhooks, or browser actions**: Out of product scope (ADR 0601, ADR 0623).

## Parallel Vertical Tickets

Five-wave acyclic DAG sequenced to avoid concurrent edits to shared hub files (`orchestrator/settings.py`, `pipeline_seams.py`, `Dockerfile`, `app.py`) while maximizing clean parallel execution:

```mermaid
flowchart LR
  subgraph W1["Wave 1 (Unblocked Frontier)"]
    T1["T1: Remove secondary surfaces & clean v1/MCP"]
    T2["T2: Safe ownership-verified uninstall (PRJ-05)"]
    T4["T4: Shared Unicode/CJK tokenizer & lexical scoring"]
  end
  subgraph W2["Wave 2"]
    T3["T3: Prod Dockerfile hygiene & move conformance profile"]
    T7["T7: Authoritative reranker stage timeout & strict scores"]
  end
  subgraph W3["Wave 3"]
    T5["T5: Inline async chunker, DP memory cap & cluster-semantic@2"]
    T6["T6: MCP UTF-8, single serialization, strict MCP_ALLOWED_* & proxy pooling"]
  end
  subgraph W4["Wave 4"]
    T8["T8: Crawl4AI/site concurrency, isolated DNS, SQLite & config cache"]
  end
  subgraph W5["Wave 5"]
    T9["T9: Retire TEI, ssrf-proxy & limiter; upgrade check, scripts & parity guards"]
  end
  T1 --> T3
  T1 --> T7
  T3 --> T5
  T4 --> T5
  T1 --> T6
  T5 --> T8
  T6 --> T8
  T7 --> T8
  T2 --> T9
  T8 --> T9
```

### `T1` — Remove durable crawl jobs, page cache/diff/watch, structured/schema extraction, and LLM planner, and clean `/v1` & MCP contracts

- **Mapped User Stories**: `US-01`, `US-02`, `US-06` (`DEFAULT_TOKEN_BUDGET` bounds, drop `MARKDOWN_EXTRACTOR`), `US-12` (dead `probe_llm`/`list_models` and duplicate `rewrite_host_for_docker`), `DSH-01` (drop `llm planner` row)
- **Blocked by**: none
- **Scope & exact changes**:
  - Delete source & script files: `orchestrator/crawl_jobs.py`, `orchestrator/crawl_job_store.py`, `orchestrator/page_cache.py`, `orchestrator/diffing.py`, `orchestrator/target_watch.py`, `orchestrator/structured_extraction.py`, `orchestrator/structured_models.py`, `orchestrator/schema_contract.py`, `orchestrator/schema_extraction.py`, `orchestrator/clients/structured_extractor.py`, `orchestrator/clients/planner.py`, `docker-compose.crawl-jobs-test.yml`, `scripts/test-crawl-jobs-compose.sh`.
  - Delete obsolete test & probe files: `orchestrator/tests/test_crawl_jobs.py`, `orchestrator/tests/test_crawl_job_api.py`, `orchestrator/tests/crawl_job_compose_probe.py`, `orchestrator/tests/test_page_cache.py`, `orchestrator/tests/test_bounded_diff.py`, `orchestrator/tests/test_target_watch.py`, `orchestrator/tests/test_structured_extraction.py`, `orchestrator/tests/test_schema_contract.py`, `orchestrator/tests/test_structured_extractor_client.py`, `orchestrator/tests/test_planner.py`.
  - `orchestrator/outcome_codes.py` & `orchestrator/tests/test_outcome_codes.py`: delete `CacheOutcomeCode` and `JobOutcomeCode`.
  - `thorondor_contracts.py`: remove `StructuredFormat`, `TargetLocator`, `TargetState`, `TargetWatch`, `MAX_TARGET_SELECTOR_CHARS`, `MAX_TARGET_TEXT_CHARS`; update `SEARCH_TOOL_DESCRIPTION`, `FETCH_TOOL_DESCRIPTION`, `CRAWL_TOOL_DESCRIPTION`.
  - `thorondor_mcp.py`: change `MCP_TOOL_ANNOTATIONS["web_fetch"]` to `ToolAnnotations(read_only_hint=True, open_world_hint=True)`.
  - `orchestrator/models.py`: set `extra="forbid"` on `SearchRequest`, `FetchRequest`, and `SiteRequest` (inherited by `MapRequest`/`CrawlRequest`) so retired REST keys fail with HTTP `422`; remove crawl-job, cache, diff, watch, structured, and planner models/fields/constants; retain duplicate-capability validation (`len(capabilities) == len(set(capabilities))`) on `FetchRequest` and `CrawlRequest`; bound `SearchStats.subquery_diagnostics` to `max_length=1 + MAX_LATER_DISCOVERY_STEPS`.
  - `orchestrator/app.py`, `orchestrator/mcp_server.py`, `thorondor_cli/mcp_proxy.py`: remove `/v1/crawl/jobs*` routes and job error handlers; remove `decompose`, `structured_formats`, `extraction_schema`, `force_refresh`, `stale_while_revalidate`, `watch` from tool signatures and proxy payloads.
  - `orchestrator/interfaces.py`, `orchestrator/pipeline.py`, `orchestrator/pipeline_seams.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/site_pipeline.py`, `orchestrator/fakes.py`: remove `QueryPlanner`, `StructuredDataExtractor`, `PageCacheRepository`, `CrawlJobManager`, `PageRefreshCoordinator`, `run_crawl_job`, job callback hooks; run search directly on `[req.query]`; simplify `fetch_pipeline.py` to live fetch only; hardcode `trafilatura` cleaner without reading `MARKDOWN_EXTRACTOR`.
  - `orchestrator/settings.py`, `.env.example`, `thorondor_cli/templates/env.example`, `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`: remove the 27 env keys for crawl jobs (13), page cache/diffs (9), LLM/subqueries (4), and `MARKDOWN_EXTRACTOR` (1); validate `1 <= default_token_budget <= MAX_TOKEN_BUDGET`; rename Compose named volume `thorondor-page-cache` → `thorondor-state`.
  - `thorondor_cli/state.py`, `thorondor_cli/tui/screens/endpoint_form.py`, `thorondor_cli/tui/screens/search_settings.py`, `thorondor_cli/tui/screens/model_mode.py`, `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/app.py` (only `build_llamacpp_env_values_from_draft` LLM fields — do not touch `uninstall`/`_stop_managed_stack`, which `T2` owns), `thorondor_cli/probe.py`: remove `llm_*` fields and `MAX_SUBQUERIES`; delete `probe_llm`, `list_models`, and duplicate `rewrite_host_for_docker` from `probe.py` (import from `state.py`); remove `llm planner` row from `DashboardScreen`.
  - Update all surviving dependent tests and golden files: `orchestrator/tests/golden/search-response-schema.json`, `orchestrator/tests/golden/search-v1-compatibility-contract.json`, `test_app_rest.py`, `test_fetch_pipeline.py`, `test_site_pipeline.py`, `test_pipeline.py`, `test_models.py`, `test_phase0_compatibility.py`, `test_mcp.py`, `test_mcp_stdio.py`, `test_settings.py`, `test_http_client_reuse.py` (drop `LlmPlanner`), `test_request_identity.py` (drop page cache and `run_crawl_job`), `test_site_api.py` (drop page cache, structured formats, and watches), `test_browser_backup.py` & `test_discovery_stage.py` (drop planner injection), `test_resource_policy.py` (move blocking cancellation test from planner to discovery/extraction), `thorondor_cli/tests/test_mcp_proxy.py`, `test_probe.py`, `test_tui_dashboard.py`, `test_tui_forms.py`, `test_tui_state.py`.
- **Per-ticket verification contract**:
  - Automated tests: happy-path REST/MCP calls return clean envelopes; `/v1/crawl/jobs*` returns `404`; every removed argument returns `422` over REST and argument error over MCP; duplicate `capabilities` returns `422`; `web_fetch` carries `read_only_hint=True`; `DEFAULT_TOKEN_BUDGET=0`/`-1`/`16001` fail `load_settings()`; parity and golden schema tests pass.
  - Live E2E: start `python scripts/mcp_conformance_server.py --port 18091`, verify `POST /v1/search`, `POST /search`, `POST /v1/fetch` (including `422` on removed field), `POST /v1/crawl/jobs` (`404`), `tools/list` (`web_fetch.annotations.readOnlyHint == true`), and run `python scripts/run_mcp_conformance.py --output-dir <temp-dir>`.
  - Gate 1: `python -m pytest semantic-chunking-service/tests orchestrator/tests -q`, `python -m pytest thorondor_cli/tests -q` (temp `THORONDOR_HOME`), `python -m ruff check thorondor_cli`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`, Compose config renders.
- **Documents to update**:
  - Delete topics: `docs/specification/search/query-planning.md`, `docs/specification/page-fetch/structured-formats.md`, `docs/specification/page-fetch/schema-extraction.md`, `docs/specification/page-fetch/page-cache.md`, `docs/specification/page-fetch/cache-maintenance.md`, `docs/specification/page-fetch/change-detection.md`, `docs/specification/page-fetch/target-watches.md`, `docs/specification/site-crawl/crawl-jobs.md`, `docs/specification/site-crawl/job-storage-and-recovery.md`, `docs/specification/agent-interface/structured-results.md`, `docs/specification/agent-interface/crawl-job-responses.md`.
  - Delete ADRs: `docs/adr/0108-*`, `0109-*`, `0210-*` through `0234-*`, `0300-*`, `0301-*`, `0303-*` through `0311-*`, `0617-*`.
  - Add ADR: `docs/adr/0631-web-fetch-is-annotated-as-read-only.md`.
  - Update ADRs: `docs/adr/0116-*`, `0120-*`, `0238-*`, `0239-*`, `0604-*`, `0623-*`, `docs/adr/README.md`.
  - Update docs & contracts (including reverse-link cleanup): `SECURITY.md`, `README.md`, `GLOSSARY.md`, `docs/README.md`, `docs/specification/README.md`, `docs/specification/references.md`, `docs/specification/implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `.agents/skills/thorondor-web-search/SKILL.md`, `docs/agents/verify.md`, `docs/specification/search/README.md`, `docs/specification/search/discovery-and-engines.md`, `docs/specification/search/passage-selection-and-reranking.md`, `docs/specification/search/degraded-modes.md`, `docs/specification/page-fetch/README.md`, `docs/specification/page-fetch/crawl4ai-client.md`, `docs/specification/page-fetch/fetch-outcomes.md`, `docs/specification/page-fetch/capabilities-and-content-limits.md`, `docs/specification/site-crawl/README.md`, `docs/specification/site-crawl/bounded-crawl.md`, `docs/specification/site-crawl/site-map.md`, `docs/specification/agent-interface/README.md`, `docs/specification/agent-interface/rest-routes.md`, `docs/specification/agent-interface/request-fields.md`, `docs/specification/agent-interface/fetch-response.md`, `docs/specification/agent-interface/search-response.md`, `docs/specification/agent-interface/site-responses.md`, `docs/specification/agent-interface/outcome-codes.md`, `docs/specification/agent-interface/mcp-tools.md`, `docs/specification/agent-interface/errors-and-status-codes.md`, `docs/specification/agent-interface/untrusted-content.md`, `docs/specification/agent-interface/stdio-routes.md`, `docs/specification/url-safety/README.md`, `docs/specification/url-safety/final-url-check.md`, `docs/specification/deployment/README.md`, `docs/specification/deployment/configuration.md`, `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/production-slice.md`, `docs/specification/deployment/upgrades.md`, `docs/specification/configurator/README.md`, `docs/specification/configurator/dashboard.md`, `docs/specification/configurator/endpoints-and-host-overlay.md`, `docs/specification/configurator/settings-files.md`, `docs/specification/configurator/stories/dashboard.md` (`DSH-01`), `docs/specification/engineering/README.md`.

### `T2` — Safe ownership-verified `thorondor uninstall` (`PRJ-05`, `BUG-03`)

- **Mapped User Stories**: `PRJ-05`
- **Blocked by**: none
- **Scope & exact changes**:
  - `thorondor_cli/project.py`:
    - Update `ensure_managed_project()` to write a JSON ownership manifest in `.thorondor-managed` (`{"version": 2, "managed_files": [...]}`) listing ONLY files that Thorondor actually created (never recording pre-existing files). Add `record_managed_file(root, relative_path)` and call it whenever Thorondor writes `.env`, `.env.llamacpp`, `docker-compose.host-endpoints.yml`, or downloaded GGUF files in `models/` (wired from `state.py` / `models.py` only for newly created files).
    - Add `read_managed_manifest(root)` returning the verified relative file list or raising `ProjectError` when `.thorondor-managed` is absent, unreadable, or a legacy unmanifested marker (conservative protection of pre-manifest directories).
    - Rewrite `remove_managed_project(project_dir)` to delete ONLY files listed in the manifest after verifying each resolved path stays inside `root` and is not a symlink (rejecting symlinks/path escapes), then delete `.thorondor-managed` and prune `searxng/`, `models/`, and `root` only if empty (never calling `shutil.rmtree(root)`).
  - `thorondor_cli/app.py` (owns ONLY `_stop_managed_stack` and `uninstall` — disjoint from `T1`):
    - In `uninstall(...)`, validate `read_managed_manifest(root)` **before** touching Docker; fail with exit `1` if invalid.
    - Require `docker` on `PATH`; inspect active containers for the Compose project (`docker compose ... ps -q` + `docker inspect --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' ...`) and verify every matching container's working directory equals `root`. If Docker is unavailable, inspection fails, or any container belongs to a different working directory, abort immediately with exit `1` and leave all files intact.
    - Run `docker compose ... down --volumes --remove-orphans` including `docker-compose.llamacpp.yml`, `.env.llamacpp`, `--profile llamacpp-models`, and `docker-compose.host-endpoints.yml` when present; if non-zero, abort with exit `1` without deleting any file.
    - Delete only manifest-owned files and print clear confirmation reporting removed managed files and whether `thorondor` was kept or removed.
  - `thorondor_cli/tests/test_app_cli.py`, `thorondor_cli/tests/test_project.py`: add comprehensive tests for unmanaged folder refusal, legacy unmanifested marker refusal, pre-existing managed-name file preservation, symlink escape rejection, Docker unavailable refusal, mismatched Compose working-dir refusal, `docker compose down` non-zero abort preserving files, `llama.cpp`/host overlay flags on shutdown, preservation of unrelated user files, and confirmation messages.
- **Per-ticket verification contract**:
  - Automated tests: all ownership, Docker-verification, symlink, abort-on-failure, and preservation scenarios pass.
  - Live E2E: under temp `THORONDOR_HOME` and `COMPOSE_PROJECT_NAME=thorondor-verify-uninstall`, initialize and start a disposable managed stack, place `notes.txt` in `THORONDOR_HOME`, run `thorondor uninstall --keep-tool` confirming containers/volumes and managed files are removed while `notes.txt` remains and confirmation prints; run `thorondor --project-dir . uninstall --keep-tool` on the checkout confirming exit `1` without Docker invocation.
  - Gate 1: `python -m pytest thorondor_cli/tests -q`, `python -m ruff check thorondor_cli`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - `docs/specification/configurator/stories/install-and-project.md` (`PRJ-05` + updated Test contract)
  - `docs/specification/configurator/installation-and-removal.md`
  - `docs/specification/configurator/managed-project.md`
  - `docs/specification/configurator/README.md`
  - `docs/adr/0711-uninstall-deletes-the-compose-volumes.md`

### `T4` — Shared Unicode/CJK tokenizer and multilingual lexical scoring (`BUG-07` part 1)

- **Mapped User Stories**: `US-04` (tokenizer & lexical scoring)
- **Blocked by**: none
- **Scope & exact changes**:
  - Create `orchestrator/text_tokens.py` implementing:
    - `iter_token_spans(text: str)` and `count_tokens(text: str)` on raw unmodified `text` (single CJK/Kana/Hangul code point OR contiguous non-whitespace non-CJK run).
    - `count_whitespace_tokens(text: str)` (`len(text.split())`, for offline historical `@1` parity tests).
    - `lexical_terms(text: str) -> set[str]`: partitions CJK/Kana/Hangul runs from non-CJK runs before normalization; applies NFKD + diacritic stripping + `casefold()` ONLY to non-CJK runs (`len > 1`); applies NFC + `casefold()` to CJK/Kana/Hangul runs (preserving Hangul syllables and voiced kana) emitting both single-character unigrams and overlapping 2-character bigrams.
  - Update `orchestrator/selection.py` (`_lexical_score`) and `orchestrator/prefilter.py` (`_score`, `filter`) to use `lexical_terms` from `orchestrator/text_tokens.py`. (Do **not** change `orchestrator/assembly.py` here — `assembly.py` transitions atomically with the producer in `T5`.)
  - Add `orchestrator/tests/test_text_tokens.py` and extend `test_selection.py` and `test_prefilter.py` covering Chinese, Japanese (voiced kana), Korean (composed/decomposed Hangul), Cyrillic, Arabic, accented-Latin, single-character CJK queries matching inside multi-character runs, mixed-script boundaries, controlled equal-upstream-score URL ranking, and >50-candidate prefiltering.
- **Per-ticket verification contract**:
  - Automated tests: all script families, voiced kana, Hangul, 1-char CJK, mixed scripts, controlled selection ordering, and >50-candidate prefilter selection pass.
  - Live E2E: run `python scripts/mcp_conformance_server.py --port 18091` and verify `POST /v1/search` with a non-ASCII query returns intact passages and citations.
  - Gate 1: `python -m pytest semantic-chunking-service/tests orchestrator/tests thorondor_cli/tests -q`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - `docs/specification/implementation.md` (add `orchestrator/text_tokens.py` → `[Search](search/README.md)`)
  - `docs/REPO_NAVIGATION_MAP.md`
  - `docs/specification/search/url-selection.md`
  - `docs/specification/search/passage-selection-and-reranking.md`
  - `docs/specification/search/README.md`

### `T3` — Production Docker image hygiene and relocate `mcp_conformance_profile.py` (`OVER-03`)

- **Mapped User Stories**: `US-12` (clean runtime image)
- **Blocked by**: `T1` (waits until `T1` deletes `docker-compose.crawl-jobs-test.yml` and `crawl_job_compose_probe.py`)
- **Scope & exact changes**:
  - Move `orchestrator/mcp_conformance_profile.py` → `scripts/mcp_conformance_profile.py`.
  - Update imports in `scripts/run_mcp_conformance.py`, `scripts/evaluate_mcp_conformance.py`, and `orchestrator/tests/test_mcp_conformance_profile.py`.
  - Update `.dockerignore` and `orchestrator/Dockerfile` to copy only runtime Python files (`orchestrator/*.py` excluding `fakes.py`, `orchestrator/clients/`, `thorondor_contracts.py`, `thorondor_mcp.py`, `thorondor_cli/__init__.py`, `thorondor_cli/mcp_proxy.py`), guaranteeing `orchestrator/tests/`, `orchestrator/fakes.py`, and test fixtures are absent from every image layer.
  - Add `orchestrator/tests/test_dockerfile_hygiene.py` verifying `orchestrator/Dockerfile` and `.dockerignore` exclude `orchestrator/tests/`, `orchestrator/fakes.py`, and `mcp_conformance_profile.py`.
- **Per-ticket verification contract**:
  - Automated tests: `test_mcp_conformance_profile.py` and `test_dockerfile_hygiene.py` pass; hygiene test fails if `fakes.py` or `tests/` would enter the image.
  - Live E2E: build `docker build -f orchestrator/Dockerfile -t thorondor-verify-t3 .` and inspect `/app/orchestrator` inside the image confirming `tests/`, `fakes.py`, and `mcp_conformance_profile.py` are absent while `python -c "import orchestrator.app"` exits `0`.
  - Gate 1: `python -m pytest semantic-chunking-service/tests orchestrator/tests thorondor_cli/tests -q`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - `docs/specification/implementation.md`
  - `docs/REPO_NAVIGATION_MAP.md`
  - `docs/specification/agent-interface/README.md`
  - `docs/specification/agent-interface/mcp-conformance.md`
  - `docs/specification/deployment/compose-stacks.md`

### `T7` — Authoritative reranker stage timeout, partial-batch preservation, strict score validation & logging (`BUG-06`, `BUG-11`)

- **Mapped User Stories**: `US-06` (`RERANKER_STAGE_TIMEOUT_S`), `US-07`
- **Blocked by**: `T1`
- **Scope & exact changes**:
  - `thorondor_contracts.py`: update `DEFAULT_RERANK_STAGE_DEADLINE_S = 45.0`.
  - `orchestrator/settings.py`, `.env.example`, `thorondor_cli/templates/env.example`, `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`: add explicit `RERANKER_STAGE_TIMEOUT_S=45` (finite `float > 0`, validated `>= RERANKER_TIMEOUT_S`; validate `math.isfinite` on float settings); pass `rerank_stage_deadline_s=settings.reranker_stage_timeout_s` to `ResourcePolicy` and `stage_timeout_s=settings.reranker_stage_timeout_s` to `RerankerClient` in `orchestrator/pipeline_seams.py`.
  - `orchestrator/observability.py`: add `"batch_index"` to `JsonFormatter` allowed fields (reusing `"event"` and `"reason"` for `reranker_batch_failed`).
  - `orchestrator/clients/reranker_client.py`:
    - Set `enforces_stage_deadline = True` and accept `stage_timeout_s: float` (finite `> 0`).
    - Enforce one authoritative monotonic stage deadline (`ends_at`) via `async with asyncio.timeout_at(min(ends_at, loop.time() + self.timeout_s)):` around each complete batch POST + read + parse; propagate `asyncio.CancelledError`; on `TimeoutError` or error, increment `batches_failed`, log `reranker_batch_failed` warning with `batch_index` and `reason` (never raw query text), stop launching new batches when `loop.time() >= ends_at`, preserve completed batch scores with floor-scored remainder (`floor_filled=True`, ADR 0121) when >= 1 batch succeeded, or raise `RerankerUnavailable` with exact telemetry when 0 succeeded.
    - Validate a finite non-boolean numeric score on every item in `_parse_payload` **before** any index-bounds or duplicate-index skip; reject batch on any missing/invalid score instead of defaulting to `0.0`.
  - `orchestrator/pipeline.py`: bypass the competing outer `asyncio.timeout` when `getattr(deps.reranker, "enforces_stage_deadline", False)` is `True` (retaining outer timeout for custom/fake `Reranker` implementations).
  - Update constructor callers & tests: `orchestrator/tests/test_reranker_client.py`, `test_pipeline.py` (including real `RerankerClient` through `run_search` with batch 1 succeeding and batch 2 hanging indefinitely), `test_observability.py`, `test_settings.py`, `test_http_client_reuse.py:81`, `test_investigation_flow.py:127`.
- **Per-ticket verification contract**:
  - Automated tests: batch 1 completes + batch 2 hangs past `stage_timeout_s` through `run_search` → `stats.reranked == True`, `stats.reranker_floor_filled == True`, batch 1 scores preserved, `stats.reranker_batches_failed == 1`, JSON log includes `event="reranker_batch_failed"`, `batch_index`, `reason`, no query text; batch 1 timeout → position fallback; caller cancellation propagates; malformed score even on out-of-range/duplicate index rejects batch; `RERANKER_STAGE_TIMEOUT_S < RERANKER_TIMEOUT_S` or `NaN`/`inf` fails `load_settings()`.
  - Live E2E: run local orchestrator against a controlled two-batch stub reranker (batch 1 succeeds, batch 2 hangs) confirming preserved scores and warning JSON log; also verify live reranking on `thorondor-verify`.
  - Gate 1: `python -m pytest semantic-chunking-service/tests orchestrator/tests thorondor_cli/tests -q`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - `docs/adr/0121-chunks-without-a-score-get-a-floor-score.md`
  - `docs/adr/0621-logs-are-json-with-listed-fields-and-a-hashed-query.md`
  - `docs/specification/search/passage-selection-and-reranking.md`
  - `docs/specification/search/degraded-modes.md`
  - `docs/specification/agent-interface/logging-and-request-ids.md`
  - `docs/specification/deployment/configuration.md`

### `T5` — Inline semantic chunking into `orchestrator`, cap DP memory & upgrade to `cluster-semantic@2` (`ARCH-03`, `BUG-07` part 2)

- **Mapped User Stories**: `US-03`, `US-04` (CJK chunking, `cluster-semantic@2` sole production strategy, shared `assembly.py`), `US-06` (`ORCHESTRATOR_MEM_LIMIT`, startup strategy validation), `SET-02`, `DEP-02`, `DSH-01` (drop `chunker` row)
- **Blocked by**: `T3`, `T4`
- **Scope & exact changes**:
  - Create `orchestrator/chunking/` (`__init__.py`, `base.py`, `strategies.py`, `recursive_splitter.py`, `embedding_client.py`, `cluster_semantic.py`, `service.py`):
    - Pure async `EmbeddingClient` on orchestrator's event loop (`httpx.AsyncClient`, `asyncio.Semaphore(embedding_concurrency)`, single retry on `502`/`503`/`504`/`TransportError`, per-text `asyncio.timeout(embedding_timeout_s)`, `X-Request-ID`, redacted logging, `aclose()`).
    - Async `ClusterSemanticChunker` awaiting `EmbeddingClient.embed(segments)` and offloading NumPy similarity matrix + DP / greedy-semantic math onto a dedicated single-worker `ThreadPoolExecutor(max_workers=1, thread_name_prefix="chunker-dp")` (closed in `aclose()`) so at most one similarity matrix exists in memory at once even across concurrent chunking slots or cancelled waits.
    - `strategies.py`: register `cluster-semantic@2` (`max_chunk_tokens=400`, `min_chunk_tokens=50`, `initial_segment_tokens=50`, `count_tokens`, CJK punctuation separators `["。", "！", "？", "；", "、", "，"]` before `" "` and `""`) as the sole production strategy. Keep `cluster-semantic@1` helper/separators strictly for offline historical parity tests.
    - `InProcessSemanticChunker` implementing `SemanticChunker` (`CHUNK_CONCURRENCY`, `CHUNK_TIMEOUT_S`, 200k-char shortening, exact span verification, `document_id`/`evidence_id`, `section_heading`, `ChunkerUnavailable`).
  - Update `orchestrator/assembly.py` (`_truncate_to_budget`, `truncate_to_char_count`) and `orchestrator/fakes.py` (`FakeChunker`, `ChunkerUnavailable` import) to use `iter_token_spans` / `count_tokens` from `orchestrator/text_tokens.py`.
  - Update `orchestrator/pipeline.py` (`ChunkerUnavailable` import) and `orchestrator/pipeline_seams.py` (`InProcessSemanticChunker`).
  - Add `numpy==2.5.5` to `orchestrator/requirements.txt` and recompile `orchestrator/requirements.lock` and `orchestrator/requirements-dev.lock` using `COMPILE_OPTIONS` from `scripts/propose_updates.py`.
  - Move chunking/embedding env keys into `orchestrator/settings.py` (validating `CHUNKER_DEFAULT_STRATEGY_VERSION` against registered production strategies, default `cluster-semantic@2`, finite float validation on `EMBEDDING_TIMEOUT_S`); remove `CHUNKER_URL`, `CHUNKER_API_KEY`, `CHUNKER_LOG_LEVEL`, `CHUNKER_MEM_LIMIT`, `THORONDOR_CHUNKER_IMAGE`.
  - Add `ORCHESTRATOR_MEM_LIMIT=1536m` to `.env.example`, `thorondor_cli/templates/env.example`, and `mem_limit: "${ORCHESTRATOR_MEM_LIMIT:?}"` on `orchestrator`/`thorondor` in all three Compose files; remove `chunker` / `thorondor-chunker` from all Compose files (moving `EMBEDDING_ENDPOINT`/`EMBEDDING_MODEL` overrides in `docker-compose.llamacpp.yml` and its CLI asset copy onto `orchestrator`); remove `THORONDOR_CHUNKER_IMAGE` and `CHUNKER_URL` from `.env.production.example` and `thorondor_cli/templates/env.production.example`.
  - Update `orchestrator/Dockerfile` to copy `orchestrator/chunking/`.
  - Delete `semantic-chunking-service/`, `orchestrator/clients/chunker_client.py`, `orchestrator/tests/test_chunker_client.py`.
  - Migrate & expand chunking tests in `orchestrator/tests/`: `test_chunking_service.py`, `test_cluster_semantic.py` (including max-1 concurrent DP worker & cancellation resilience), `test_recursive_splitter.py`, `test_embedding_client.py`, `test_chunking_parity.py` (`@2` Latin + CJK + historical `@1` parity), `test_assembly.py` (CJK verbatim budget truncation), `test_chunk_stage.py`, `test_http_client_reuse.py`, `test_pipeline.py`, `test_settings.py`; update `scripts/gen_cluster_semantic_golden.py` and generate `orchestrator/tests/golden/cluster_semantic@2*.json` (plus copy `cluster_semantic@1*.json`).
  - Update `thorondor_cli/state.py` (`overlay_needed` true only when `mode == "byo"` and `host_rewritten`; `host_endpoints_overlay_text` emits only `orchestrator.extra_hosts`), `thorondor_cli/tui/screens/dashboard.py` (drop `chunker` row), `thorondor_cli/tests/test_tui_state.py`, `test_deploy.py`, `test_tui_dashboard.py`, `test_propose_updates.py` (single service `("orchestrator",)`), `test_requirement_locks.py`.
  - Update CI, tooling & metadata: `scripts/check_requirement_locks.py`, `scripts/propose_updates.py` (`SERVICES = ("orchestrator",)`), `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1`, `.github/workflows/release-guard.yml`, `.github/workflows/publish-images.yml`, `.github/workflows/propose-updates.yml`, `.github/workflows/sonar.yml`, `scripts/sonar.ps1`, `sonar-project.properties`, `pyproject.toml`, `CONTRIBUTING.md`, `docs/knowledge-base.json`.
- **Per-ticket verification contract**:
  - Automated tests: in-process chunking, max-1 DP concurrency & timeout resilience, embedding concurrency/retry/timeout, all fallback paths, `cluster-semantic@2` Latin+CJK golden parity, historical `@1` offline parity, CJK verbatim assembly truncation, `SET-02`/`DEP-02` host overlay, `DSH-01` component table, lock check, `test_propose_updates.py`, startup failure on unknown/legacy `CHUNKER_DEFAULT_STRATEGY_VERSION`, Compose failure on blank `ORCHESTRATOR_MEM_LIMIT`.
  - Live E2E: run isolated `thorondor-verify` llama.cpp stack confirming no `chunker` container exists, multi-segment English and CJK searches return exact verbatim passages (`include_raw_markdown=true` slice verification), stopping `embedding` degrades cleanly to `cluster-semantic-greedy-token`, and host-local BYO overlay renders cleanly with `orchestrator.extra_hosts` only.
  - Gate 1: `python -m pytest orchestrator/tests thorondor_cli/tests -q`, `python -m ruff check thorondor_cli`, `python scripts/check_requirement_locks.py`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`, Compose config renders.
- **Documents to update**:
  - Delete topic: `docs/specification/chunking/chunk-request-and-response.md`.
  - Delete ADRs: `docs/adr/0401-*`, `0408-*`, `0413-*`, `0414-*`, `0415-*`, `0416-*`, `0417-*`, `0423-*`, `0702-*`, `0807-*`.
  - Add ADRs: `docs/adr/0425-chunking-runs-in-process-asynchronously.md`, `docs/adr/0426-tokens-count-unicode-words-and-cjk-characters.md`, `docs/adr/0716-generated-overlay-for-host-local-model-servers.md`, `docs/adr/0817-orchestrator-has-a-memory-limit.md`.
  - Update ADRs: `docs/adr/0122-*`, `0123-*`, `0135-*`, `0140-*`, `0402-*`, `0409-*`, `0600-*`, `0620-*`, `0801-*`, `0808-*`, `0812-*`, `docs/adr/README.md`.
  - Update docs & contracts: `docs/knowledge-base.json`, `docs/specification/README.md`, `docs/specification/references.md`, `docs/specification/implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/DOCUMENTATION_GOVERNANCE.md`, `GLOSSARY.md`, `THIRD-PARTY-NOTICES.md`, `CONTRIBUTING.md`, `docs/agents/verify.md`, `docs/specification/chunking/README.md`, `docs/specification/chunking/semantic-grouping.md`, `docs/specification/chunking/embedding-requests.md`, `docs/specification/chunking/fallbacks.md`, `docs/specification/chunking/offsets-and-exact-mode.md`, `docs/specification/chunking/strategy-versions-and-golden-files.md`, `docs/specification/search/README.md`, `docs/specification/search/response-assembly.md`, `docs/specification/search/evidence-identity.md`, `docs/specification/search/degraded-modes.md`, `docs/specification/agent-interface/health.md`, `docs/specification/agent-interface/request-limits.md`, `docs/specification/agent-interface/logging-and-request-ids.md`, `docs/specification/deployment/README.md`, `docs/specification/deployment/configuration.md`, `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/production-slice.md`, `docs/specification/deployment/images-and-releases.md`, `docs/specification/configurator/README.md`, `docs/specification/configurator/endpoints-and-host-overlay.md`, `docs/specification/configurator/dashboard.md`, `docs/specification/configurator/stories/settings.md` (`SET-02`), `docs/specification/configurator/stories/deploy.md` (`DEP-02`), `docs/specification/configurator/stories/dashboard.md` (`DSH-01`), `docs/specification/engineering/README.md`, `docs/specification/engineering/quality-checks.md`.

### `T6` — MCP UTF-8 serialization, single-pass REST serialization, strict `MCP_ALLOWED_*` lifecycle, and pooled `mcp_proxy` client (`BUG-05`, `BUG-09`, `PERF-01`)

- **Mapped User Stories**: `US-05`, `US-06` (`MCP_ALLOWED_HOSTS`/`MCP_ALLOWED_ORIGINS` + ADR 0802), `US-11`
- **Blocked by**: `T1`
- **Scope & exact changes**:
  - `thorondor_mcp.py`: change `_call_tool_result` to `json.dumps(payload, ensure_ascii=False, separators=(",", ":"))` and `_serialized_size` to `len(result.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8"))`.
  - `orchestrator/app.py`: `_run_http_operation` serializes `encoded = response.model_dump_json().encode("utf-8")` once, enforces `max_response_bytes`, returns `Response(content=encoded, media_type="application/json")` with explicit `response_model=...` on all five POST routes (`/v1/search`, `/search`, `/v1/fetch`, `/v1/map`, `/v1/crawl`).
  - `orchestrator/settings.py`, `orchestrator/pipeline.py`, `orchestrator/pipeline_seams.py`, `orchestrator/fakes.py`, `orchestrator/mcp_server.py`, `orchestrator/app.py`, `thorondor_cli/assets/docker-compose.yml`:
    - Load `mcp_allowed_hosts` and `mcp_allowed_origins` strictly in `Settings` (required non-empty CSV, fail-fast on missing/blank); pass via `PipelineDeps` (`fakes.deps(...)` supplies explicit test allowlists).
    - Delete `DEFAULT_MCP_ALLOWED_HOSTS`, `DEFAULT_MCP_ALLOWED_ORIGINS`, `_csv_env` from `mcp_server.py`; provide `build_mcp_http_app(allowed_hosts, allowed_origins)` creating a fresh stateless Streamable HTTP app at `/`.
    - Mount one ASGI dispatcher at `/mcp` owned by `app.lifespan` (creating the transport app from `get_deps()` on startup, running `session_manager.run()`, and resetting cleanly on shutdown so repeated test lifespans work deterministically).
    - Remove redundant `model_dump_json()` in `_bounded_response`; enforce full-result UTF-8 size budget in `wrap_mcp_tool` / `bounded_call_tool_result`.
    - Forward `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` in `thorondor_cli/assets/docker-compose.yml`.
  - `thorondor_cli/mcp_proxy.py`: reuse one shared `httpx.AsyncClient` across tool calls (passing per-request `timeout=timeout_s` on `client.stream(...)`), with deterministic shutdown/cleanup hook on exit.
  - Tests: `orchestrator/tests/test_mcp.py`, `test_mcp_wire.py`, `test_app_rest.py`, `test_settings.py`, `thorondor_cli/tests/test_mcp_proxy.py`, `test_mcp_proxy_wire.py`.
- **Per-ticket verification contract**:
  - Automated tests: CJK MCP responses emit unescaped UTF-8, pass at exact limit and reject at `+1` byte; missing/blank `MCP_ALLOWED_HOSTS`/`MCP_ALLOWED_ORIGINS` fails `load_settings()` and lifespan startup; `/health` works without env vars; `/mcp` enforces allowlists across repeated lifespans; `mcp_proxy` reuses one `AsyncClient` across sequential calls and closes on exit.
  - Live E2E: run `python scripts/mcp_conformance_server.py --port 18091`, inspect raw UTF-8 responses over `/mcp` and `thorondor-mcp` stdio (multiple sequential calls on one process), verify custom `Host`/`Origin` enforcement, and run `python scripts/run_mcp_conformance.py --output-dir <temp-dir>`.
  - Gate 1: `python -m pytest orchestrator/tests thorondor_cli/tests -q`, `python -m ruff check thorondor_cli`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - `docs/adr/0612-an-oversized-response-is-refused-not-cut.md`
  - `docs/adr/0613-mcp-accepts-only-allowed-host-and-origin-values.md`
  - `docs/adr/0802-explicit-environment-keys.md` (remove `MCP_ALLOWED_*` exception; document zero magic strings/defaults rationale for server & Compose plus explicit standalone client exception)
  - `docs/specification/agent-interface/mcp-tools.md`
  - `docs/specification/agent-interface/access.md`
  - `docs/specification/agent-interface/stdio-routes.md`
  - `docs/specification/deployment/configuration.md`
  - `docs/specification/engineering/README.md`

### `T8` — Crawl4AI cleanup, `/robots.txt` fix, concurrent deterministic site crawl, isolated DNS timeout, SQLite schedule optimization, abandoned-reservation refund & SearXNG `/config` cache (`ARCH-02`, `ARCH-04`, `ARCH-05`, `ARCH-09`, `PERF-01`, `OVER-03`)

- **Mapped User Stories**: `US-06` (`DNS_LOOKUP_TIMEOUT_S`, `SEARXNG_CONFIG_CACHE_TTL_S`), `US-08`, `US-09`, `US-10`, `US-12` (dead Crawl4AI helpers)
- **Blocked by**: `T5`, `T6`, `T7`
- **Scope & exact changes**:
  - `orchestrator/clients/crawl4ai_client.py` & `orchestrator/tests/test_crawl4ai_client.py`: delete dead `_page_from_payload`, `_page_from_item`, `_result_items` and migrate the 21 unit tests to async outcome extraction (`fetch` / `_outcome_from_payload`); honor `FetchOptions.check_robots_txt: bool | None = None`; accept optional async `before_dispatch` hook inside per-host/global concurrency slots so host politeness waits happen right before actual dispatch.
  - `orchestrator/types.py`, `orchestrator/resource_policy.py`, `orchestrator/crawl_policy.py`, `orchestrator/site_pipeline.py`, `orchestrator/politeness.py`, `orchestrator/pipeline.py`, `orchestrator/pipeline_seams.py`, `orchestrator/fakes.py`:
    - Add `check_robots_txt: bool | None = None` to `FetchOptions`; pass `check_robots_txt=False` in `_robots_for` while preserving `SITE_CRAWLER` identity.
    - Add `crawl_concurrency: int` to `ResourcePolicy` (wired from `Settings` and `fakes.deps`).
    - Update `CrawlFrontier` with `in_flight` state tracking, concurrency-safe redirect deduplication, and `cancel_queued(reason="page_limit_reached")`.
    - Replace serial loop in `_crawl_pages` with bounded concurrency up to `min(deps.resource_policy.crawl_concurrency, remaining_page_budget)`: synchronously reserve page-attempt slots before launching tasks, run host politeness at dispatch time via `before_dispatch`, commit results/links deterministically, and cancel unattempted queued records with `"page_limit_reached"`.
  - `orchestrator/url_safety.py`, `orchestrator/settings.py`, `orchestrator/pipeline_seams.py`, `orchestrator/fakes.py`: add finite `DNS_LOOKUP_TIMEOUT_S=5` (`> 0`) on `UrlSafetyPolicy`; isolate blocking DNS resolution onto a dedicated bounded `ThreadPoolExecutor(max_workers=MAX_URL_SAFETY_CONCURRENCY, thread_name_prefix="url-safety-dns")` with permit release bound to thread completion so stalled lookups fail closed without starving SQLite or DP workers. Update direct `UrlSafetyPolicy` constructors in `test_app_rest.py:161` and `test_pipeline.py:401`.
  - `orchestrator/source_schedule.py`, `orchestrator/interfaces.py`, `orchestrator/discovery_stage.py`:
    - Track `_initialized_file: tuple[int, int] | None` (`(st_dev, st_ino)`), running `CREATE TABLE IF NOT EXISTS` + `PRAGMA quick_check(1)` once per opened/recreated file, publishing only after success and clearing before recovery or on error.
    - Add `waited: bool = False` to `Reservation` (set `True` when `reserve()` sleeps/retries).
    - Add `sent: bool = True` to `release(...)`; when `sent=False`, refund `period_requests = max(0, state.period_requests - 1)` within the active period while preserving existing `pause_ends_at` semantics.
  - `orchestrator/clients/searxng_client.py`, `orchestrator/discovery_stage.py`, `orchestrator/discovery_check.py`, `orchestrator/settings.py`, `orchestrator/pipeline_seams.py`, `orchestrator/fakes.py`: add finite `SEARXNG_CONFIG_CACHE_TTL_S=5` (`>= 0`, `0` disables caching), cache only successful parsed `/config` responses using `asyncio.get_running_loop().time()`, accept `refresh: bool = False` on `known_sources(...)`, skip redundant post-reservation `/config` when `not reservation.waited` and cache is fresh, and force `refresh=True` whenever `reservation.waited` is `True`.
  - Update `.env.example`, `thorondor_cli/templates/env.example`, and all three Compose files with `DNS_LOOKUP_TIMEOUT_S` and `SEARXNG_CONFIG_CACHE_TTL_S`.
  - Tests: `test_crawl4ai_client.py`, `test_request_identity.py`, `test_site_pipeline.py` (reverse completion order, duplicate redirects, failed attempts, robots refusals, `max_pages=1`), `test_politeness.py` (dispatch-time pacing under contention and `403`/`429`), `test_robots_policy.py`, `test_url_safety_async.py` (stalled DNS isolation), `test_source_schedule.py` (startup-only `quick_check`, same-instance corruption recovery, file replacement, partial abandonment, rollover, late release), `test_discovery_stage.py` (exact `/config` counts for immediate, waited, expired, `TTL=0`, and engine disappearing during wait), `test_searxng_client.py`, `test_discovery_check.py`, `test_settings.py`.
- **Per-ticket verification contract**:
  - Automated tests: every concurrency, politeness, robots-flag, DNS isolation, SQLite init/recovery, allowance-refund, and `/config`-cache count test passes.
  - Live E2E: run local orchestrator against controlled multi-page & counting SearXNG/Crawl4AI stubs confirming `/robots.txt` `check_robots_txt: false`, overlapping concurrent page fetches within `max_pages`, exact `/config` hit counts, and DNS timeout fail-closed while `/health` stays responsive.
  - Gate 1: `python -m pytest orchestrator/tests thorondor_cli/tests -q`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`.
- **Documents to update**:
  - Add ADR: `docs/adr/0519-dns-lookups-have-an-explicit-timeout.md`.
  - Update `docs/adr/README.md`.
  - `docs/specification/page-fetch/crawl4ai-client.md`
  - `docs/specification/site-crawl/bounded-crawl.md`
  - `docs/specification/site-crawl/site-map.md`
  - `docs/specification/site-crawl/robots-policy.md`
  - `docs/specification/site-crawl/politeness.md`
  - `docs/specification/url-safety/README.md`
  - `docs/specification/url-safety/address-policy.md`
  - `docs/specification/search/discovery-and-engines.md`
  - `docs/specification/deployment/configuration.md`

### `T9` — Retire `bundled-models` (TEI), remove `ssrf-proxy` and `searxng/limiter.toml`, add legacy-upgrade detection, fix deploy/smoke scripts & enforce Compose parity (`BUG-02`, `BUG-12`, `ARCH-08`, `OVER-04`)

- **Mapped User Stories**: `US-12`, `US-13`, `MDL-03` (retire `MDL-01`), `DSH-01`
- **Blocked by**: `T2`, `T8`
- **Scope & exact changes**:
  - Remove `ssrf-proxy/` (`proxy.py`, `Dockerfile`), `orchestrator/tests/test_ssrf_proxy.py`, `plans/retained-proxy-removal/`, `egress-proxy`/`thorondor-egress-proxy` services, and 12 `PROXY_*`/`THORONDOR_EGRESS_PROXY_IMAGE` env vars across `.env*.example`, `thorondor_cli/templates/*`, Compose files, `thorondor_cli/state.py` (`INTEGER_KEYS`), `.github/workflows/publish-images.yml`, `.github/workflows/release-guard.yml`.
  - Remove `searxng/limiter.toml`, `thorondor_cli/assets/searxng/limiter.toml`, and `searxng/limiter.toml` from `thorondor_cli/project.py` (`MANAGED_ASSETS`) and `scripts/check-release-guard.*`.
  - Retire `bundled-models` (TEI):
    - Remove TEI `embedding`/`reranker` service blocks from `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml`; add explicit `restart: unless-stopped` and `networks: [internal]` to `embedding`/`reranker` in `docker-compose.llamacpp.yml` and `thorondor_cli/assets/docker-compose.llamacpp.yml`.
    - Remove `THORONDOR_TEI_IMAGE`, `EMBEDDING_MODEL_REVISION`, `RERANKER_MODEL_REVISION` from `.env*.example` and `thorondor_cli/templates/*`; update `.env.example` and `thorondor_cli/templates/env.example` defaults to `EMBEDDING_ENDPOINT=http://embedding:8080`, `EMBEDDING_MODEL=bge-m3`, `RERANKER_ENDPOINT=http://reranker:8080`, `RERANKER_MODEL=bge-reranker-v2-m3`, `RERANKER_PATH=/reranking`.
    - Update `thorondor_cli/state.py` (`Mode = Literal["byo", "llamacpp"]`, `_mode_from_env`, `_profile_for_mode`, `build_env_values`, and add incompatible legacy-project detection in `compute_issues` flagging Compose files referencing retired `chunker`, `egress-proxy`, or `bundled-models` / `THORONDOR_TEI_IMAGE` as `Manual repair` errors without overwriting files), `thorondor_cli/tui/screens/model_mode.py` (remove `bundled-models (TEI)` button), `scripts/propose_updates.py` (remove TEI from `IMAGES`), `.github/workflows/release-guard.yml` (remove `Validate bundled Compose config`, validate base + `llamacpp-models` + `production`), `.github/workflows/publish-images.yml` (single matrix entry `thorondor-orchestrator`).
    - Update `thorondor_cli/tests/test_tui_forms.py`, `test_tui_state.py`, `test_tui_dashboard.py`, `test_project.py`, `test_propose_updates.py`, `orchestrator/tests/test_settings.py`, `test_discovery_configuration.py`.
  - Fix deploy & smoke scripts (`BUG-02`, `BUG-12`):
    - `scripts/deploy-llamacpp.sh` & `scripts/deploy-llamacpp.ps1`: invoke `thorondor --project-dir . download-models`.
    - `scripts/deploy.sh`, `scripts/deploy.ps1`, `scripts/smoke.sh`, `scripts/smoke.ps1`: support repeatable Compose/env files and profile (defaulting to `llama.cpp`: `docker-compose.yml` + `docker-compose.llamacpp.yml`, `.env` + `.env.llamacpp`, `PROFILE=llamacpp-models`, while allowing explicit BYO with `PROFILE=""`); prepare missing GGUF files in `./models/` when `llamacpp-models` is active; check `$LASTEXITCODE` on every native `docker` call in PowerShell; forward active Compose files, env files, profile, `HEALTH_URL`, and `SEARCH_URL` cleanly into `smoke.sh` / `smoke.ps1`; set executable git mode `100755` on `scripts/smoke.sh`; fix prefilter check from `>= 50` to `> 50` in `smoke.sh` and `smoke.ps1`. Add scripted tests exercising both Bash and PowerShell smoke boundary conditions at `chunks_produced` = 49, 50, and 51.
  - Static topology check & production DNS guidance (`ARCH-08`): extend `scripts/check_compose_egress.py` verifying `--control-peer-service` joins at least one network not marked `internal: true` in Compose; update `orchestrator/tests/test_compose_egress.py` positive fixture and add negative test; document live external `app-network` DNS check in `production-slice.md`, `networks.md`, and `troubleshooting.md`.
  - Release-guard Compose parity & Dockerfile check (`OVER-04`): add `scripts/check_compose_parity.py` enforcing field-allowlisted structural equality between `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` (with negative tests for env, network, volume, healthcheck, dependency, and privilege drift in `orchestrator/tests/test_compose_egress.py`); invoke `check_compose_parity.py` and verify `orchestrator/Dockerfile` excludes `tests/` and `fakes.py` in both `scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1`.
- **Per-ticket verification contract**:
  - Automated tests: Compose parity positive + negative tests, egress DNS positive + negative tests, scripted Bash/PowerShell smoke boundary tests (49/50/51), legacy-project detection test, `MDL-03`, `DSH-01`, `test_propose_updates.py`, `test_settings.py`, `git ls-files -s scripts/smoke.sh` == `100755`.
  - Live E2E: under `COMPOSE_PROJECT_NAME=thorondor-verify`, run `.\scripts\deploy-llamacpp.ps1` end-to-end (confirming `./models/` download target, `/health` `ok`, 5 containers with zero `chunker`/`egress-proxy`, passing smoke search), run `bash scripts/smoke.sh` (default + `INVESTIGATION=true`), run both `.\scripts\check-release-guard.ps1` and `bash scripts/check-release-guard.sh`, verify `thorondor --project-dir <legacy-dir> doctor` reports upgrade error without editing files, and tear down cleanly with `docker compose ... down`.
  - Gate 1: `python -m pytest orchestrator/tests thorondor_cli/tests -q`, `python -m ruff check thorondor_cli`, `python scripts/check_requirement_locks.py`, `python scripts/docs/check_knowledge_base.py`, `.\scripts\check-release-guard.ps1`, `bash scripts/check-release-guard.sh`, base/`llamacpp-models`/`production` `docker compose config -q`.
- **Documents to update**:
  - Delete topic: `docs/specification/url-safety/egress-proxy.md`.
  - Delete ADRs: `docs/adr/0107-*`, `0517-*`, `0804-*`.
  - Add ADR: `docs/adr/0818-llamacpp-is-the-sole-bundled-model-profile.md`.
  - Update ADRs: `docs/adr/0501-*`, `0512-*`, `0703-*`, `0800-*`, `0801-*`, `0803-*`, `0809-*`, `0814-*`, `docs/adr/README.md`.
  - Update docs & contracts: `docs/knowledge-base.json`, `docs/specification/implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `GLOSSARY.md`, `README.md`, `SECURITY.md`, `THIRD-PARTY-NOTICES.md`, `docs/agents/verify.md`, `docs/specification/search/README.md`, `docs/specification/search/discovery-and-engines.md`, `docs/specification/url-safety/README.md`, `docs/specification/url-safety/networks.md`, `docs/specification/url-safety/compose-egress-check.md`, `docs/specification/deployment/README.md`, `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/configuration.md`, `docs/specification/deployment/deploy-scripts.md`, `docs/specification/deployment/smoke-check.md`, `docs/specification/deployment/model-servers.md`, `docs/specification/deployment/production-slice.md`, `docs/specification/deployment/images-and-releases.md`, `docs/specification/deployment/upgrades.md`, `docs/specification/deployment/troubleshooting.md`, `docs/specification/deployment/upstream-components.md`, `docs/specification/configurator/README.md`, `docs/specification/configurator/model-modes.md`, `docs/specification/configurator/managed-project.md`, `docs/specification/configurator/configuration-checks.md`, `docs/specification/configurator/stories/models.md` (remove `MDL-01`, update `MDL-03`), `docs/specification/configurator/stories/dashboard.md` (`DSH-01`), `docs/specification/engineering/README.md`, `docs/specification/engineering/quality-checks.md`.
