# Investigation: Linked knowledge base for Thorondor

External reference: the Epic in `FeanorsCodeSL/company` (organization members only).

## Destination

Thorondor's documentation meets the linked knowledge base standard of the `document` skill: every fact has one home that an agent reaches by links from `AGENTS.md`, every statement matches the code at `c831736`, and `scripts/docs/check_knowledge_base.py` runs in the release guard. No product code and no test changes.

## Decisions-so-far

- **The code wins over the documentation.** Where the two disagree, the page is corrected to what the code does and the code is reported for `/triage`. Considered: fixing the code in this effort. Rationale: the standard allows no product change here. This settles every audit row whose fix class was "fix the doc or the code", such as the read-write SearXNG mount and the llama.cpp download folder.
- **One home for environment variables**: `docs/specification/deployment/configuration.md`. Considered: `README.md`, which `AGENTS.md:116-117` also names. Rationale: `README.md` is written for people; the other capabilities explain what a setting does and link its row.
- **Record number base `0`.** The repository has no decision record, so ticket NN owns `(NN−1)×100` to `NN×100−1`.
- **`docs/architecture/` is converted and deleted.** Its seven pages mix capabilities; their passages move to topics through the coverage fragments.
- **No old plan has an unimplemented remainder in the working tree.** `docs/plans/`, `docs/reviews/`, `docs/benchmarks/` and `docs/foundational design/` exist only in Git history. They are sources of reasons for decision records, never links.
- **The removal of the retained proxy gets its own effort.** `docs/architecture/overview.md:71` and `docs/architecture/security.md:48` describe it as pending work, and the consumer it waited for is gone (see [Exploration & Evidence](#exploration--evidence)).
- **`test_roots`** are `orchestrator/tests`, `semantic-chunking-service/tests` and `thorondor_cli/tests`. **`story_citation_patterns`** stays `[]`: no test cites a story ID. **`ticket_key_pattern`** stays `null`: tickets are GitHub issue numbers. **`generated`** stays `[]`. **`history_homes`** keeps its default.
- **`excluded`** permanently holds `orchestrator/tests/fixtures/**`: `orchestrator/tests/test_phase0_compatibility.py:337-338` reads the two Markdown files there as test input.
- **`source_areas`** is the list in `spec.md`; run against the working tree on 2026-12-22 it matches 98 paths, and the capability split assigns every one.
- **The in-process stdio entry point is documented as supported.** `orchestrator/mcp_server.py:358-359` has a live consumer that starts it inside the orchestrator container. Two readers had classed it as test-only. It starts its own runtime, so it is supported only with `CRAWL_JOBS_ENABLED=false`, the default: `docs/architecture/deployment.md:103-105` allows one process per job database.
- **Untriaged weaknesses stay out of committed files.** This repository is public. The seven research notes (`plans/linked-knowledge-base/research/`) stay in the checkout that wrote them, ignored through `.git/info/exclude`; a link to a note resolves only there. Considered: committing sanitized notes. Rationale: Git history would keep a detail that a later review finds sensitive.

The repository owner approved these nine on 2026-12-22:

- **Capability split.** Agreed: eight capabilities plus `engineering`:

  | Capability | Owns |
  |---|---|
  | `search` | Turning a query into ranked, cited passages from the live web |
  | `page-fetch` | Reading known URLs: typed outcomes, structured extraction, the optional page cache, change detection and target watches |
  | `site-crawl` | Mapping and crawling one site within limits, robots policy included, and durable crawl jobs |
  | `chunking` | The standalone service that splits text into semantic chunks |
  | `url-safety` | Which addresses may be contacted, how a URL is identified, and the isolated egress of the crawler |
  | `agent-interface` | The REST and MCP contracts, error shapes, request limits, health, logging and MCP conformance |
  | `configurator` | The `thorondor` command and dashboard a person uses to configure, deploy and connect the stack |
  | `deployment` | The Compose stacks, images, environment variables, deploy and smoke scripts, and releases |
  | `engineering` | Conventions, tests, quality checks and continuous integration |

  Alternative: one capability per source folder, which leaves `orchestrator/` with five unrelated behaviors on one page.
- **Product contracts.** Agreed: `user_facing` is `true`, with contracts only for the `configurator`, the one part a person operates directly. Ten actions have no test that proves them: `doctor`, choosing BYO with `Apply`, cancelling a download, saving the endpoints form, the `Test connection` button, saving the search settings, the content of `Validate`, progress and failure on the `Deploy` screen, running the installer, and removing the tool. Agreed: list them for triage and accept them as recorded exceptions to reading criterion 8. Alternatives: write those tests first in their own effort; or `false`, with no contracts.
- **Tengwar integration text.** Agreed: delete it and describe `docker-compose.production.yml` as a generic slice that joins an external network. Alternative: keep a page for a consumer that no longer exists.
- **What the public pages say about weaknesses.** Agreed: a page that promises a protection the code does not give is corrected at once, because operators rely on it; an exploitable defect is described only in the private Epic in `FeanorsCodeSL/company` until it is fixed. Alternative: publish nothing about either until the code is fixed, which leaves false promises in place.
- **Links to private repositories.** Agreed: only `docs/agents/` and the engineering page link the private shared standards, pinned to a commit and marked as organization-only; no page names a private host. Alternative: no link at all, which breaks reading criterion 10 because the shared rules would have to be copied.
- **Support policy in `SECURITY.md:7`.** It says fixes target the default branch "until tagged releases exist"; `v0.1.0` and `v2026.8.8` exist. Agreed: "Security fixes land on `main` and ship in the next release. Older releases get no fixes." Alternative: a stated support period per release.
- **Quality command.** Agreed: `scripts/check-release-guard.sh` and `.ps1` run the checker, so `.github/workflows/release-guard.yml:20` and `.github/workflows/publish-images.yml:50` enforce it. Alternative: list it only among the Gate 1 commands, where nothing enforces it.
- **Facts about third parties.** Agreed: one `external_state` page, `docs/specification/deployment/upstream-components.md`, holds image architectures, model licenses and sizes with a `Last verified:` line; `THIRD-PARTY-NOTICES.md` keeps names and license texts and links the lock files for versions, which have drifted (`THIRD-PARTY-NOTICES.md:61`, `THIRD-PARTY-NOTICES.md:64`, `THIRD-PARTY-NOTICES.md:68`). Alternative: keep versions there and correct them by hand.
- **The live verification session.** Agreed: approve one session on this workstation in the Compose project `thorondor-verify`, with the image and model downloads (about 1.3 GB of models) and at most ten live searches. Alternative: verify without the full stack, which leaves search, crawling and deployment pages checked only against code and tests.

## Open decisions

- **Ready next**: none.
- **Fog**: none.

## Exploration & Evidence

### Audit verdict

Audited at `c831736` on 2026-12-22 with the master checker `1.0.0`: **not compliant**. The rows are in the `## Audit rows` section of seven local notes, one per source area. Every one of their 2,111 `path:line` citations exists. Rows overlap where two areas share a page.

| Note | Area | Rows |
|---|---|---|
| [orchestrator](research/orchestrator.md) | `orchestrator/` | 56 |
| [scripts and deployment](research/scripts-and-deployment.md) | `scripts/`, Compose, environment templates, workflows | 63 |
| [thorondor-cli](research/thorondor-cli.md) | `thorondor_cli/`, the root MCP modules | 50 |
| [semantic-chunking-service](research/semantic-chunking-service.md) | `semantic-chunking-service/` | 43 |
| [ssrf-proxy](research/ssrf-proxy.md) | `ssrf-proxy/`, egress topology | 36 |
| [mcp-conformance](research/mcp-conformance.md) | MCP surface, `tools/mcp-conformance/` | 33 |
| [searxng](research/searxng.md) | `searxng/` | 31 |

Rows no reader owns:

| Rule ID or criterion | `path:line` | Evidence | Fix class |
|---|---|---|---|
| `KB-SKELETON` (16) | `CLAUDE.md:1`, `GLOSSARY.md:1`, `docs/DOCUMENTATION_GOVERNANCE.md:1`, `docs/README.md:1`, `docs/REPO_NAVIGATION_MAP.md:1`, `docs/adr/README.md:1`, `docs/agents/domain.md:1`, `docs/agents/issue-tracker.md:1`, `docs/agents/triage-labels.md:1`, `docs/agents/verify.md:1`, `docs/knowledge-base.json:1`, `docs/specification/README.md:1`, `docs/specification/engineering/README.md:1`, `docs/specification/implementation.md:1`, `docs/specification/references.md:1`, `scripts/docs/check_knowledge_base.py:1` | The path is missing. `repo-init` has written the four `docs/agents/` pages since the audit | `needs-decision` |
| `KB-REACH` (16) | Line `1` of every tracked Markdown file except `AGENTS.md` | `AGENTS.md` names pages in backticks and links none | `needs-decision` |
| `KB-ROUTER` | `AGENTS.md:151` | 166 lines at the audit; the limit is 150 | `needs-decision` |
| `KB-HISTORY` (6) | `README.md:410`, `README.md:464`, `README.md:515`, `docs/architecture/overview.md:25`, `docs/architecture/overview.md:112`, `docs/architecture/pipeline-workflow.md:240` | Two history phrases and four uses of `2026-07-28`, the MCP protocol revision, outside inline code | `one-outcome` |
| Criterion 5 | `README.md:242-857` | API, protocol and configuration reference in the page written for people | `needs-decision` |
| Criterion 7 | `docs/architecture/overview.md:13` | The only map of components; no capability has a folder | `needs-decision` |
| Criterion 8 | `thorondor_cli/app.py:21` | A person operates the command and the dashboard; 16 features have no contract ([list](research/thorondor-cli.md#features-without-a-product-contract)) | `needs-decision` |
| Criterion 12 | `AGENTS.md:23-58` | The router explains behavior and lacks the route-by-need table, `## Workflow` and `## Engineering standards` | `needs-decision` |

### Inventory

| Folder | Markdown files | Lines |
|---|---|---|
| Repository root | 6 | 1,344 |
| `docs/architecture/` | 7 | 1,590 |
| `.agents/skills/thorondor-web-search/` | 1 | 31 |
| `semantic-chunking-service/tests/golden/` | 1 | 12 |
| `orchestrator/tests/fixtures/web_intelligence/` | 2 | 52 (test input) |

Counts at `c831736`. A place is a distinct pair of page and first line, so two notes that cite the same line count once.

- **Contradictions with the code**: 233 places cited by criterion 1 rows.
- **Temporal passages**: 49 places.
- **Facts another repository or project owns**: 66 places.
- **Decision candidates**: 165 entries, with overlaps between notes, each with its source or "not recorded".
- **Code that reads documentation**: only `orchestrator/tests/test_phase0_compatibility.py:337-338`, on the excluded fixtures.

### Findings that shape the plan

- **Tengwar has removed its Thorondor integration** (checked in the Tengwar checkout). `README.md:196-240`, `docs/architecture/deployment.md:87-97` and `AGENTS.md:79-82` describe a recipe that does not exist.
- **The managed install cannot finish a deployment.** `.env.example:12-14` selects images `0.1.0`; `thorondor_cli/deploy.py:165` waits for `/health`; no published image tag has that route. Evidence: the registry's tag list for `thorondor-orchestrator`, read on 2026-12-22 (`0.1.0` to `0.1.2`, `2026.7.30`, `2026.8.8`, `latest`); the `0.1.0` image's revision label, which names the `v0.1.0` commit; and `orchestrator/app.py` at the commit each `git-` tag names. The images themselves were not run. Live checks of the documentation use images built from source.
- **`scripts/deploy-llamacpp.sh:78` and `scripts/deploy-llamacpp.ps1:89` download the models outside the checkout** and then stop. `thorondor --project-dir . download-models` puts them in place, and [verify.md](../../docs/agents/verify.md) uses it.
- **Some pages promise a protection the code does not give.** The rows are in the local notes; the decision on weaknesses above settles how the pages are corrected.

### Code that looks wrong

The section of that name in each note lists the code findings with location and effect. All of them go to triage; none changes in this effort.

### Checks that ran on this workstation

On 2026-12-22, Windows, Python 3.13: 834 orchestrator and chunker tests and 92 CLI tests passed, both release guards passed, the three Compose renders exited `0`, and Ruff passed. The application with faked dependencies, the chunking service alone and `thorondor doctor` answered as [verify.md](../../docs/agents/verify.md) states. The full stack was not started.

### Outside review

Codex (`gpt-6.3-astra`, high effort) reviewed `spec.md` read-only on 2026-12-22 and found the ticket graph, the path ownership and the record blocks sound. `spec.md` incorporates its verified findings: the notes out of Git, the contract exceptions, `CODE_OF_CONDUCT.md`, one ordered live session, the limit of the stdio route, owners for shared decisions and external facts, and checks that can fail.

## Out of scope

- Every code finding, the failing release job included: `/triage` takes them.
- Removing the retained proxy or the production slice.
- Renaming tests to cite story IDs.
- Documentation in other repositories.
