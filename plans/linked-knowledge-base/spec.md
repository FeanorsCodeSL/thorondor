# Spec: Linked knowledge base for Thorondor

The audit, the inventory and the reasons behind each choice are in [investigation.md](investigation.md). The rules a converted repository meets are in the `document` skill's `references/standard.md` ("the standard").

## Problem & Destination

**Problem.** The audit at `c831736` is not compliant: 39 checker findings and 312 rows in seven research notes. The 13 root and `docs/architecture/` pages hold 2,934 lines. In them, 233 places contradict the code, 49 passages describe the past or unfinished work, and 66 state facts another project owns. No page was reachable by links, none of the decisions behind today's behavior (165 candidate entries) has a record, and `README.md` holds the API and configuration reference.

**Destination.** `python scripts/docs/check_knowledge_base.py` exits `0` with no temporary `excluded` entry, `docs/architecture/` is gone, and the release guard runs the checker. Every reading criterion of the standard holds, with one recorded exception to criterion 8: an action of the configurator that no test proves has no story and is listed for triage.

## User Stories

- **US-01 — Find anything from the entry point.** Starting from `AGENTS.md`, an agent reaches the answer to each of ten fixed questions within three links, and each answer matches the code.
- **US-02 — Every part of the system is documented.** For each part, a reader learns what it is responsible for, how it behaves, where to change it, how it is checked, how it is called and why it is built that way.
- **US-03 — Decisions keep their reasons.** Every decision that explains today's behavior is written down once. Where nobody recorded the reason, the page says so, and you get the list to review.
- **US-04 — The documentation describes today.** No page tells the reader about earlier versions, unfinished work or plans, and nothing describes the Tengwar integration, which no longer exists.
- **US-05 — Broken documentation fails the check.** The same check that guards a release also fails on a broken link or a missing page and names the file and line.
- **US-06 — You can confirm what the configurator does.** Each thing a person can do with the `thorondor` command and dashboard has a short, plain description with conditions you can check, and each one names the test that proves it. Where no test exists, you get the list instead of a claim.
- **US-07 — Suspicious code is reported, not changed.** Every case is listed for triage with its location and effect, and no product code changes. An exploitable weakness is described only in private until it is fixed.
- **US-08 — A newcomer can start from the README.** A person learns what Thorondor does, starts it by one route that works, and finds the rest by links, without reading a reference manual.

## Architectural & Behavioral Decisions

### Capability split

Every path that `source_areas` matches has one owner.

| Capability | Owns | Source paths |
|---|---|---|
| `search` | Turning a query into ranked, cited passages from the live web | `orchestrator/pipeline.py`, `orchestrator/merge.py`, `orchestrator/normalize.py`, `orchestrator/selection.py`, `orchestrator/prefilter.py`, `orchestrator/assembly.py`, `orchestrator/content_dedup.py`, `orchestrator/markdown_cleaner.py`, `orchestrator/evidence_quality.py`, `orchestrator/evidence_metadata.py`, `orchestrator/clients/planner.py`, `orchestrator/clients/searxng_client.py`, `orchestrator/clients/chunker_client.py`, `orchestrator/clients/reranker_client.py`, `searxng` |
| `page-fetch` | Reading known URLs: typed outcomes, structured extraction, the optional page cache, change detection and target watches | `orchestrator/fetch_pipeline.py`, `orchestrator/page_cache.py`, `orchestrator/diffing.py`, `orchestrator/target_watch.py`, `orchestrator/structured_extraction.py`, `orchestrator/schema_contract.py`, `orchestrator/clients/crawl4ai_client.py`, `orchestrator/clients/structured_extractor.py` |
| `site-crawl` | Mapping and crawling one site within limits, robots policy included, and durable crawl jobs | `orchestrator/site_pipeline.py`, `orchestrator/crawl_policy.py`, `orchestrator/robots_policy.py`, `orchestrator/sitemap_policy.py`, `orchestrator/politeness.py`, `orchestrator/crawl_jobs.py`, `orchestrator/crawl_job_store.py`, `docker-compose.crawl-jobs-test.yml`, `scripts/test-crawl-jobs-compose.sh` |
| `chunking` | The standalone service that splits text into semantic chunks | `semantic-chunking-service/chunking`, `semantic-chunking-service/tests`, `semantic-chunking-service/Dockerfile`, `scripts/gen_cluster_semantic_golden.py` |
| `url-safety` | Which addresses may be contacted, how a URL is identified, and the isolated egress of the crawler | `orchestrator/url_safety.py`, `orchestrator/url_identity.py`, `ssrf-proxy`, `scripts/check_compose_egress.py` |
| `agent-interface` | The REST and MCP contracts, error shapes, request limits, health, logging and MCP conformance | `orchestrator/app.py`, `orchestrator/mcp_server.py`, `orchestrator/models.py`, `orchestrator/outcome_codes.py`, `orchestrator/observability.py`, `orchestrator/resource_policy.py`, `orchestrator/mcp_conformance_profile.py`, `thorondor_contracts.py`, `thorondor_mcp.py`, `thorondor_cli/mcp_proxy.py`, `tools/mcp-conformance`, `scripts/evaluate-mcp-conformance.py`, `scripts/mcp-conformance-server.py`, `scripts/run-mcp-conformance.py` |
| `configurator` | The `thorondor` command and dashboard a person uses to configure, deploy and connect the stack | `thorondor_cli/__init__.py`, `thorondor_cli/app.py`, `thorondor_cli/catalog.py`, `thorondor_cli/deploy.py`, `thorondor_cli/envfile.py`, `thorondor_cli/models.py`, `thorondor_cli/probe.py`, `thorondor_cli/project.py`, `thorondor_cli/secret.py`, `thorondor_cli/state.py`, `thorondor_cli/assets`, `thorondor_cli/harness`, `thorondor_cli/templates`, `thorondor_cli/tests`, `thorondor_cli/tui`, `scripts/install.sh`, `scripts/install.ps1` |
| `deployment` | The Compose stacks, images, environment variables, deploy and smoke scripts, and releases | `docker-compose.yml`, `docker-compose.llamacpp.yml`, `docker-compose.production.yml`, `.env.example`, `.env.llamacpp.example`, `.env.production.example`, `orchestrator/settings.py`, `orchestrator/Dockerfile`, `scripts/deploy.sh`, `scripts/deploy.ps1`, `scripts/deploy-llamacpp.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/smoke.sh`, `scripts/smoke.ps1`, `.github/workflows/publish-images.yml` |
| `engineering` | Conventions, tests, quality checks and continuous integration | `orchestrator/__init__.py`, `orchestrator/clients/__init__.py`, `orchestrator/fakes.py`, `orchestrator/interfaces.py`, `orchestrator/types.py`, `orchestrator/tests`, `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1`, `scripts/check_requirement_locks.py`, `scripts/sonar.ps1`, `.github/workflows/release-guard.yml`, `.github/workflows/sonar.yml`, `scripts/docs/**` |

### Checker configuration

| Key | Value |
|---|---|
| `checker_version` | `1.0.0` |
| `user_facing` | `true`; contracts exist only under `configurator` |
| `source_areas` | `orchestrator/*.py`, `orchestrator/clients/*.py`, `orchestrator/Dockerfile`, `orchestrator/tests`, `semantic-chunking-service/chunking`, `semantic-chunking-service/tests`, `semantic-chunking-service/Dockerfile`, `ssrf-proxy`, `searxng`, `thorondor_cli/*`, `thorondor_*.py`, `scripts/*`, `tools/*`, `docker-compose*.yml`, `.env*.example`, `.github/workflows/*` |
| `test_roots` | `[]` until ticket 11 sets `orchestrator/tests`, `semantic-chunking-service/tests`, `thorondor_cli/tests` |
| `story_citation_patterns` | `[]` |
| `external_state` | `docs/specification/deployment/upstream-components.md` |
| `history_homes` | `docs/adr/**`, `CHANGELOG.md`, `plans/**` |
| `generated` | `[]` |
| `excluded`, permanent | `orchestrator/tests/fixtures/**` |
| `excluded`, temporary until ticket 11 | `docs/architecture/**`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD-PARTY-NOTICES.md`, `.agents/skills/**`, `semantic-chunking-service/tests/golden/README.md`, `docs/adr/**`, `docs/specification/*/stories/**` |
| `ticket_key_pattern` | `null` |

### Rules of this conversion

- **Behavior as it is.** A page describes what the code does. A page that cannot be true until code changes describes today's behavior, and the case goes to the findings fragment.
- **One home per shared fact.** Environment variables: `docs/specification/deployment/configuration.md`. Status codes, error bodies and field tables of every route and tool: `agent-interface`. Network topology and egress: `url-safety`. Secrets: `deployment`. Evidence identity: `search`. Another capability links the page.
- **Links between parallel tickets.** A capability ticket links another capability only through that capability's `README.md`, which exists as a stub from ticket 01. Ticket 11 replaces a link with the exact topic where that shortens a route.
- **Decision records.** Base `0`; ticket NN owns `(NN−1)×100` to `NN×100−1`. The sources are the `Decision candidates` of the notes. A candidate belongs to the capability that owns the path implementing it, except the shared ones in [Shared decisions](#shared-decisions). A deleted document is a source for the reason and is never linked.
- **Tengwar.** No page describes the Tengwar recipe, network or registry. `docker-compose.production.yml` is described as an image-only slice that joins the external network `THORONDOR_APP_NETWORK` and expects model services there.
- **The in-process stdio entry point** of `orchestrator/mcp_server.py` is a row of the `agent-interface` `Surface` table. It starts its own runtime, so the page supports it only with `CRAWL_JOBS_ENABLED=false`; `site-crawl` owns the rule of one process per job database, and `agent-interface` links it.
- **Protocol revision.** `2026-07-28` is always written as inline code.
- **Private repositories.** The shared standards are linked by GitHub URL pinned to one commit, recorded in `docs/specification/references.md`, only from `docs/agents/` and the `engineering` capability, and marked "organization members only". No page names a private host, address or path.
- **Weaknesses.** A page that promises a protection the code does not give is corrected to what the code does. A defect that someone could exploit is reported to the coordinator of the effort in the implementer's final message, never in a page, a fragment, a ticket or the Proof Bundle. Every file, ticket body and Proof Bundle is read for such text before it is committed or posted.
- **Research notes** stay in the main checkout, ignored by Git. A ticket reads them there by absolute path.
- **`SECURITY.md`** states: "Security fixes land on `main` and ship in the next release. Older releases get no fixes."
- **`THIRD-PARTY-NOTICES.md`** keeps component names, license texts and provenance; versions are read from the lock files and Compose files it links.
- **`CONTRIBUTING.md`** becomes a short page for contributors that links the engineering page and the Gate 1 commands; it keeps no second list of commands.

### Shared decisions

| Decision | Record owned by ticket |
|---|---|
| `/health` reports only its own process, on every service | 07 |
| No built-in authentication; loopback binding by default | 07 |
| `thorondor-mcp` is a REST proxy; contracts shared by the two root modules | 07 |
| Crawler networks, gateway priority and the retained proxy | 06 |
| SearXNG runs unmodified; its engines and result format | 02 |
| Evidence identity and exact slices, across the orchestrator and the chunker | 02 |
| SQLite with one process, one worker and one replica | 04 |
| Image pins and publication, for every image | 09 |
| Every environment key explicit, with no fallback | 09 |
| Bring-your-own model endpoints; deploy scripts kept beside the dashboard | 09 |
| A managed project that runs published images | 08 |

### Facts other projects own

| Fact | Treatment | Ticket |
|---|---|---|
| MCP specification, SDK and conformance scenarios | Linked at the pinned revision or version; a page states only what this repository's code or tests show | 07 |
| Crawl4AI and SearXNG internals, image architectures, model licenses and sizes, minimum Docker versions | `docs/specification/deployment/upstream-components.md`, checked at the source on the day its `Last verified:` line names; a fact that cannot be checked is dropped | 09 |
| Robots rules | RFC 9309 is linked; the page states what the parser does | 04 |
| Claude Code, Codex and OpenCode configuration formats | The page states what the code writes and makes no claim about the client | 08 |
| Chunking algorithm, splitter, component licenses | `THIRD-PARTY-NOTICES.md` | 11 |
| Shared engineering standards and commit policy | Linked, organization members only | 10 |
| Imladris and Tengwar | Dropped | 08, 09 |

## Story Verification Matrix

Every row includes `python scripts/docs/check_knowledge_base.py` exiting `0`. Each failure check runs in a scratch clone (`git clone` into a temporary directory), names the rule it expects, and passes again once the defect is removed.

| Story ID | Automated Tests (Happy Path + Edge Cases) | Live User-Perspective E2E Check |
|---|---|---|
| `US-01` | `KB-REACH` and `KB-LINK` report nothing. Failure: without the `CLAUDE.md` link in `AGENTS.md`, `KB-REACH` names `CLAUDE.md` | A fresh agent given only the repository answers the ten questions of ticket 11. The Proof Bundle records each answer, the files opened, at most three links, and the code line that confirms it |
| `US-02` | `KB-CAPABILITY`, `KB-TOPIC` and `KB-MAP` report nothing. Failure: without the `ssrf-proxy` row of `implementation.md`, `KB-MAP` names `ssrf-proxy` | The documented behavior of each capability is exercised in [the live session](#the-live-session) |
| `US-03` | `KB-ADR` reports nothing with `docs/adr/**` included. Failure: a record without its `Governs ` line fails `KB-ADR`. By review: every candidate of the notes has a record or a stated reason for none, and each reason matches its source | A fresh agent finds the reason for one named behavior per capability. The records without a known reason are listed in the Proof Bundle |
| `US-04` | `KB-HISTORY` reports nothing without temporary exclusions. Failure: a page with "no longer" fails `KB-HISTORY`. `git grep -n -i tengwar -- '*.md' ':!plans' ':!docs/adr' ':!docs/agents'` returns nothing | `docker compose --env-file .env.example --env-file .env.production.example -f docker-compose.production.yml config --format json` shows the external network, and the services attached to it, as the production page states |
| `US-05` | Both release guards pass. Failure: with one broken link, `check-release-guard.sh` and `check-release-guard.ps1` exit nonzero and print `KB-LINK` with the file and line | The `release-guard` job of the Draft pull request passes and its log shows the checker's summary line |
| `US-06` | `KB-CONTRACT` reports nothing, and every test a contract names passes. Failure: in a clone whose configuration sets `test_roots` and a `story_citation_patterns` regex, a test citing `DSH-99` fails `KB-STORY` | With `THORONDOR_HOME` set to a new directory: `thorondor doctor` prints the documented status, and each dashboard screen shows the documented fields. `Wire MCP` is opened but not applied; its effect is proved by `thorondor_cli/tests/test_harness.py` |
| `US-07` | `git diff main...HEAD` changes only Markdown, `docs/knowledge-base.json` and the vendored checker, plus two reviewed hunks: the checker call in each release guard and the `/.worktrees/` line of `.gitignore`. Failure: the review of the diff for the private findings' locations and terms reports any match | Every code finding of the notes and of the findings fragments has one row in `plans/documentation-findings/investigation.md`, or a private record |
| `US-08` | `KB-LINK` reports nothing for `README.md` | A fresh reader follows the start route of the README, and nothing else, until `/health` is `ok` and a search returns passages with `stats.reranked=true` |

### The live session

One Verifier runs one session on the integration branch, on this workstation, under the isolation rules of [verify.md](../../docs/agents/verify.md). It sends at most ten live searches and crawls only `https://example.com` and one public site of its choice, with `max_pages` at most `5`. Approval of this spec authorizes this session, with its image and model downloads.

1. Without the stack: the chunking service (05), the application with faked dependencies, with `thorondor-mcp` over stdio against it (07), the configurator (08), the engineering commands (10) and the failure checks of the matrix.
2. `bash scripts/test-crawl-jobs-compose.sh`, which uses and cleans its own Compose project (04).
3. Start the full stack by the README's start route (09, `US-08`).
4. A search (02); a fetch with `structured_formats` `links` and a refused private address (03, 06); a map and a crawl (04); the rendered networks against the running containers (06); `tools/list` through the in-process stdio entry point in the orchestrator container (07).
5. Set `CRAWL_JOBS_ENABLED=true` and `PAGE_CACHE_ENABLED=true` and recreate the orchestrator: create, poll and cancel a job (04, 07); fetch one page twice and read the documented cache states (03).
6. Stop the reranker, run one search with the documented degraded result (02), and start the reranker again.
7. Stop the stack with the documented command (09).

## Out of Scope

- Changes to product code and tests, including every code finding, the failing `release` job and the install that selects an image without `/health`.
- Removing the retained proxy: ticket 11 opens it as its own effort.
- Renaming tests to cite story IDs.
- Changes in other repositories.

## Tickets

Ticket NN of a capability writes only inside `docs/specification/<capability>/`, its record block in `docs/adr/`, and four fragments in `plans/linked-knowledge-base/fragments/`: `NN-glossary.md`, `NN-navigation.md`, `NN-findings.md` and `NN-coverage.md`.

| Ticket | Blocked by | Stories |
|---|---|---|
| 01 Skeleton, checker and README | none | `US-01`, `US-04`, `US-05`, `US-08` |
| 02 Search | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 03 Page fetch | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 04 Site crawl | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 05 Chunking | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 06 URL safety | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 07 Agent interface | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 08 Configurator | 01 | `US-02`, `US-03`, `US-04`, `US-06`, `US-07` |
| 09 Deployment | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 10 Engineering | 01 | `US-02`, `US-03`, `US-04`, `US-07` |
| 11 Consolidation | 02 to 10 | `US-01` to `US-08` |

Waves: 01, then 02 to 10 in parallel, then 11. No ticket has an external reference key.

### Ticket 01: skeleton, checker and README

1. Render the skeleton templates and one stub `README.md` per capability: title, breadcrumb, ownership line and the required `##` headings.
2. Write `docs/specification/implementation.md` from the capability split.
3. Vendor the checker byte for byte and write `docs/knowledge-base.json` as above, with the temporary exclusions.
4. Rewrite `AGENTS.md` and `README.md` from their templates, and link `CODE_OF_CONDUCT.md` from `docs/README.md`. The README's start route is the llama.cpp stack built from source, in the order [verify.md](../../docs/agents/verify.md) gives; the one-line install is not offered as a start route while the image it selects lacks `/health`. Their legacy text stays readable as `git show c831736:<path>`.
5. Run the checker from both release guards, after the lock check (`scripts/check-release-guard.sh:76`, `scripts/check-release-guard.ps1:101-104`), and add it to the Gate 1 list of `docs/agents/verify.md`. Point `docs/agents/domain.md` at the glossary, the records and `docs/specification/stories.md`.
6. Add `/.worktrees/` to `.gitignore`.

- **Documents to update**: `AGENTS.md`, `CLAUDE.md`, `README.md`, `GLOSSARY.md`, `docs/README.md`, `docs/DOCUMENTATION_GOVERNANCE.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/adr/README.md`, `docs/agents/domain.md`, `docs/agents/verify.md`, `docs/specification/README.md`, `docs/specification/implementation.md`, `docs/specification/references.md`, `docs/specification/stories.md`, and the `README.md` of each of the nine capabilities.
- **Gate 1**: the full list of [verify.md](../../docs/agents/verify.md#gate-1-deterministic-checks-reference), and the failure checks of `US-01` and `US-05`.
- **Gate 2**: a fresh agent answers where the checker runs, which capability owns `orchestrator/page_cache.py` and how the stack is started, with the evidence `US-01` records; then the live check of `US-08`.

### Tickets 02 to 10: one per capability

Each ticket fills every section of its `README.md`, writes one topic per rule or behavior, writes its records, and accounts for every legacy passage about its source paths in the coverage fragment. The passages of a page that several capabilities share are divided by subject; ticket 11 checks that none is left over. The fragments have these columns:

| Fragment | Content |
|---|---|
| `NN-glossary.md` | Terms in the glossary format of the standard |
| `NN-navigation.md` | Rows for the pages ticket 11 merges, under one heading per target page |
| `NN-findings.md` | `path:line`, effect, evidence, and the note row it comes from or `new` |
| `NN-coverage.md` | Legacy `path:lines`; `moved`, `linked` or `dropped`; the target page or the reason. Then one row per decision candidate: its record, or the reason for none |

| Ticket | Folder and records | Topics | Input notes |
|---|---|---|---|
| 02 | `docs/specification/search/`, `0100`–`0199` | Query planning, discovery and engines, URL selection, cleaning and deduplication, passage selection and reranking, degraded modes, response assembly, evidence identity | [orchestrator](research/orchestrator.md), [searxng](research/searxng.md) |
| 03 | `docs/specification/page-fetch/`, `0200`–`0299` | Fetch outcomes, capabilities and content limits, structured extraction, page cache, cache maintenance command, change detection, target watches | [orchestrator](research/orchestrator.md) |
| 04 | `docs/specification/site-crawl/`, `0300`–`0399` | Site map, bounded crawl, robots policy, sitemaps, politeness, crawl jobs, job storage and recovery | [orchestrator](research/orchestrator.md) |
| 05 | `docs/specification/chunking/`, `0400`–`0499` | Chunk request and response, semantic grouping, fallbacks, strategy versions and golden files, offsets and exact mode | [semantic-chunking-service](research/semantic-chunking-service.md) |
| 06 | `docs/specification/url-safety/`, `0500`–`0599` | Address policy, domain lists, final-URL check, URL roles, crawler egress and networks, the retained proxy | [ssrf-proxy](research/ssrf-proxy.md), [orchestrator](research/orchestrator.md) |
| 07 | `docs/specification/agent-interface/`, `0600`–`0699` | REST routes and fields, errors and status codes, MCP tools and results, MCP protocol rules, stdio routes, request limits, health, logging and request IDs, MCP conformance | [mcp-conformance](research/mcp-conformance.md), [orchestrator](research/orchestrator.md), [thorondor-cli](research/thorondor-cli.md) |
| 08 | `docs/specification/configurator/`, `0700`–`0799` | Managed project, modes and models, endpoints and host overlay, deployment from the dashboard, agent client wiring, and the contracts below | [thorondor-cli](research/thorondor-cli.md) |
| 09 | `docs/specification/deployment/`, `0800`–`0899` | Compose stacks, configuration, secrets, deploy and smoke scripts, production slice, images and releases, upgrades, upstream components | [scripts-and-deployment](research/scripts-and-deployment.md), [searxng](research/searxng.md) |
| 10 | `docs/specification/engineering/`, `0900`–`0999` | None unless a convention needs its own page | [scripts-and-deployment](research/scripts-and-deployment.md) |

Ticket 08 also writes the contracts in `docs/specification/configurator/stories/`:

| Contract | Prefix | Features of the note it covers |
|---|---|---|
| `install-and-project.md` | `PRJ` | One-line install, managed project, project selection, help, uninstall |
| `dashboard.md` | `DSH` | Dashboard, keyboard navigation, issue list, refresh, `doctor` |
| `models.md` | `MDL` | Model mode, model download |
| `settings.md` | `SET` | Endpoints, connection test, search and crawl settings |
| `deploy.md` | `DEP` | Validate, deploy |
| `agent-clients.md` | `WIR` | Wire MCP, `thorondor-mcp` |

A story states only what an existing test proves. A feature without a test gets a row in `08-findings.md` instead of a story.

- **Documents to update**: the ticket's `README.md`, its topics and records, its contracts (ticket 08) and its four fragments.
- **Gate 1**: the full list of [verify.md](../../docs/agents/verify.md#gate-1-deterministic-checks-reference).
- **Gate 2**: a fresh agent answers where the capability's behavior is described, where its source is mapped and where its decisions are recorded, with the evidence `US-01` records. Then the steps of [the live session](#the-live-session) that name the ticket.

### Ticket 11: consolidation

1. Merge the fragments into `GLOSSARY.md`, `docs/adr/README.md`, `docs/README.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/specification/README.md`, `docs/specification/implementation.md`, `docs/specification/references.md` and `docs/specification/stories.md`.
2. Reconcile before anything is deleted: every legacy passage, decision candidate and code finding of the notes has a coverage row, a record, a findings row, a private record or a stated reason. Merge two records that state one decision. Then delete `docs/architecture/` and `semantic-chunking-service/tests/golden/README.md`.
3. Rewrite `CONTRIBUTING.md`, `SECURITY.md` and `THIRD-PARTY-NOTICES.md` by the rules above, correct `.agents/skills/thorondor-web-search/SKILL.md`, and link the four from `docs/README.md`, beside `CODE_OF_CONDUCT.md`.
4. Remove every temporary `excluded` entry and set `test_roots`.
5. Write `plans/documentation-findings/investigation.md` from the findings fragments and the actions without a test, ready for `/triage`, and `plans/retained-proxy-removal/investigation.md`. Neither describes an exploitable defect; those go to the private Epic.
6. List the records whose reason is unknown in the Proof Bundle.
7. Run the fresh-reader check with these questions:
   1. Where is the behavior of a site crawl described?
   2. Which capability owns `orchestrator/target_watch.py`?
   3. What must be updated when a REST route is added?
   4. Where is the decision that `/health` contacts no other service recorded, and what was its reason?
   5. Where is the documentation checker run?
   6. What does "target watch" mean?
   7. Which test proves that a caller cannot widen the operator's domain allowlist?
   8. How is a change to chunking verified against the running system?
   9. Which entry points does the agent interface expose, and who may call them?
   10. What may a person do on the dashboard's `Mode` screen, and how is it confirmed?

- **Documents to update**: every document named in steps 1 to 5.
- **Gate 1**: the full list of [verify.md](../../docs/agents/verify.md#gate-1-deterministic-checks-reference), with only the permanent exclusion left, and every failure check of the matrix.
- **Gate 2**: the fresh-reader check with the ten questions, and [the live session](#the-live-session).
