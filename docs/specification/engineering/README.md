# Engineering
[System specification](../README.md)

How to change this repository: the rules to read for each kind of change, when the change is done, and the conventions the code follows. Read the row for your change before you edit. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

- The conventions on this page.
- The seams of the orchestrator pipeline: `orchestrator/interfaces.py`, `orchestrator/pipeline_seams.py`, `orchestrator/types.py`, `orchestrator/fakes.py` and the empty package files `orchestrator/__init__.py` and `orchestrator/clients/__init__.py`.
- The orchestrator suite `orchestrator/tests`. [Chunking](../chunking/README.md) and [Configurator](../configurator/README.md) own the suites of their packages.
- The checks and the workflows `.github/workflows/release-guard.yml` and `.github/workflows/sonar.yml`: [Quality checks](quality-checks.md) says what each check verifies and where it runs.
- The [endurance check](../../agents/verify.md#endurance-check) of a running deployment: `scripts/endurance.py`.
- The weekly [update proposals](quality-checks.md#update-proposals): `scripts/propose_updates.py` and `.github/workflows/propose-updates.yml`. [Deployment](../deployment/README.md) owns `.github/workflows/publish-images.yml`.

Rules that every repository of the organization shares are linked, never copied: the [engineering standards](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/docs/engineering/README.md) (organization members only), with their pages on [principles](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/docs/engineering/principles.md), [testing](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/docs/engineering/testing.md) and [Python](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/docs/engineering/languages/python.md) (organization members only). A contributor without access needs only this page and the pages it links in this repository.

## Your change

The row "Any change" applies to every change, together with the row of its kind.

| Your change | Rules to read | Done when |
|---|---|---|
| Any change | [Scope of a change](#scope-of-a-change), [Commits and pull requests](#commits-and-pull-requests), [Documentation governance](../../DOCUMENTATION_GOVERNANCE.md) | The documents the [review triggers](../../DOCUMENTATION_GOVERNANCE.md#review-triggers) name are updated and the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) exit `0` |
| Python code of a service: `orchestrator/`, `semantic-chunking-service/chunking/`, `ssrf-proxy/` | The capability that owns the path in the [implementation map](../implementation.md), [Python code](#python-code), [Pipeline seams](#pipeline-seams) | A test fails without the change and passes with it, and the [live check](../../agents/verify.md#fast-per-ticket--per-bug-live-checks) of the behavior gives its expected signal |
| Code of the configurator: `thorondor_cli/` | [Configurator](../configurator/README.md), [Python code](#python-code) | `python -m pytest thorondor_cli/tests -q` and `python -m ruff check thorondor_cli` exit `0` |
| A schema or contract of a REST route or an MCP tool | [Agent interface](../agent-interface/README.md), [Contracts](#contracts) | The contract tests of [Contracts](#contracts) pass, with the golden schema updated in the same change when the search response changes |
| A test, a fixture or a fake | [Tests](#tests) | The test fails when the behavior it names is broken, and the suite passes without a network |
| An environment variable | [Deployment](../deployment/README.md), [Files copied into the configurator](#files-copied-into-the-configurator) | The settings loader reads it, `REQUIRED` in `orchestrator/tests/test_settings.py` names it when the orchestrator requires it, the environment template and its copy hold it, every Compose file whose service reads it passes it, and both release guards pass |
| A Python dependency | [Dependencies and locks](#dependencies-and-locks) | `python scripts/check_requirement_locks.py` exits `0`, the suites pass with the locked versions, and [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) names a component that is new |
| A Compose file or an image pin | [Deployment](../deployment/README.md), [URL safety](../url-safety/README.md) for a crawler network, [Files copied into the configurator](#files-copied-into-the-configurator) | The three Compose renders of the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) and both release guards pass, and `IMAGES` in `scripts/propose_updates.py` names a third-party image that is new |
| A file that `thorondor_cli/assets` or `thorondor_cli/templates` copies | [Files copied into the configurator](#files-copied-into-the-configurator) | Source and copy change together, and both release guards pass |
| A script in `scripts/` | The capability that owns the script in the [implementation map](../implementation.md), [Release guard](quality-checks.md#release-guard) | A script with a Bash and a PowerShell version changes in both, and each version ran. A change of `scripts/update-searxng.sh` ran on Linux |
| A workflow | [Workflows](quality-checks.md#workflows), and [Deployment](../deployment/README.md) for `publish-images.yml` | The jobs of the `release-guard` workflow pass on the pull request |
| Documentation | [Documentation governance](../../DOCUMENTATION_GOVERNANCE.md) | `python scripts/docs/check_knowledge_base.py` exits `0` and each claim matches the code |

## Conventions

### Scope of a change

- Keep a change surgical: edit what its purpose needs, follow the style of the module, and leave unrelated code, formatting and files as they are.
- Add no abstraction, option or layer for a need that does not exist.
- Keep these properties, which their capabilities define: equal results over REST and MCP, closed outcome codes, bounded and cancellable work ([Agent interface](../agent-interface/README.md)), the address checks ([URL safety](../url-safety/README.md)), the robots policy ([Site crawl](../site-crawl/README.md)), the `untrusted` label on page content ([Search](../search/README.md)), and storage that stays off until the operator enables it ([Page fetch](../page-fetch/README.md), [Site crawl](../site-crawl/README.md)).
- Never copy, vendor or adapt source, tests or text from Wigolo, Firecrawl, SearXNG or Crawl4AI. SearXNG and Crawl4AI run as upstream images that the orchestrator calls over HTTP. Decision 0901 in [Architectural decisions](#architectural-decisions) has the reason.
- Commit no third-party source and no model weights; `.gitignore` excludes `models/`.

### Python code

- Python 3.13, four-space indentation, `snake_case` functions and modules, `PascalCase` classes, and type annotations on functions and data.
- The request and response bodies of the REST routes, the MCP tools and the chunking service are Pydantic models in `orchestrator/models.py`, `orchestrator/structured_models.py` and `semantic-chunking-service/chunking/models.py`; `thorondor_contracts.py` holds the types that the orchestrator and `thorondor-mcp` share. A value that passes between pipeline stages is a dataclass in `orchestrator/types.py`.
- `thorondor_cli/` imports nothing from `orchestrator/`; only its tests do. Code that both need is in `thorondor_contracts.py` or `thorondor_mcp.py`.
- Write no explanatory comment: names, types and tests carry the intent, and explanations go in the documentation. The comments in `semantic-chunking-service/`, in some scripts and in some YAML files are not a model for new code. Decision 0904 in [Architectural decisions](#architectural-decisions) has the reason.
- `thorondor_cli/` passes Ruff ([Ruff](quality-checks.md#ruff)). The other Python folders do not pass its rules, so do not reformat them as part of another change.

### Pipeline seams

- `orchestrator/interfaces.py` holds one small `Protocol` per replaceable part: `QueryPlanner`, `SearchDiscovery`, `DiscoverySchedule`, `DiscoveryBackup`, `SelectionPolicy`, `ContentExtractor`, `StructuredDataExtractor`, `PageCacheRepository`, `MarkdownCleaner`, `SemanticChunker`, `CandidatePrefilter`, `Reranker` and `ResultAssembler`. Decision 0900 in [Architectural decisions](#architectural-decisions) has the reason.
- `PipelineDeps` in `orchestrator/pipeline.py` carries one object per seam. `build_deps_from_settings` in `orchestrator/pipeline_seams.py` builds the production objects, and `deps(**overrides)` in `orchestrator/fakes.py` builds the test objects.
- `DiscoveryDeps` and `SourceDeps` in `orchestrator/discovery_stage.py` and `OperatorDomainLists` in `orchestrator/selection.py` name the fields of `PipelineDeps` that those stages read. A caller that is not the pipeline, such as `orchestrator/discovery_check.py`, passes an object with only these fields.
- `orchestrator/fakes.py` holds deterministic fakes. The prefix says how a fake behaves: `Fake` succeeds, `Empty` returns nothing, `Partial` returns part of the result, and `Down` raises.
- `scripts/mcp_conformance_server.py` serves the same fakes, so a change to a fake also changes the MCP conformance run and the [application with faked dependencies](../../agents/verify.md#application-with-faked-dependencies).
- No type checker runs in this repository. A fake or an implementation that does not match its `Protocol` fails only in a test that calls it.

### Tests

Run `python -m pytest` from the repository root: some tests open files by a path relative to it, and `test_requirement_locks.py`, `test_propose_updates.py` and `test_endurance.py` in `thorondor_cli/tests/` import the `scripts` folder. [verify.md](../../agents/verify.md#prerequisites-and-environment-setupteardown) has the environment, and its [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) have the commands.

| Suite | Covers |
|---|---|
| `orchestrator/tests` | The orchestrator, `ssrf-proxy/proxy.py`, `scripts/check_compose_egress.py` and the MCP conformance profile |
| `semantic-chunking-service/tests` | The chunking service and its golden files |
| `thorondor_cli/tests` | The command, the dashboard, `thorondor-mcp`, `scripts/check_requirement_locks.py`, `scripts/propose_updates.py`, `scripts/endurance.py` against a fake MCP command, and two parts that are skipped where no `sh` exists: the job `publish` of `propose-updates`, and `scripts/update-searxng.sh` against a fake Docker command |

- Put a test in the suite of the code it covers, and name it after the condition and the outcome.
- Test pure policy with a unit test and no fake, an HTTP contract with the FastAPI `TestClient`, and code that calls another service with a fake or a stubbed HTTP transport.
- A suite needs no container and no internet access. `orchestrator/tests/test_mcp_wire.py`, `orchestrator/tests/test_mcp_stdio.py` and `thorondor_cli/tests/test_mcp_proxy_wire.py` start a local server on a free loopback port.
- A test of a wait or a deadline spends no real time: `run_in_virtual_time` in `orchestrator/tests/virtual_time.py` runs it on a loop whose clock jumps to the next timer.
- A new test writes only under `tmp_path`. Set `THORONDOR_HOME` to a temporary folder before you run `thorondor_cli/tests`: `test_download_models_subcommand_rejects_unknown_args` in `thorondor_cli/tests/test_app_cli.py` creates the managed project there.
- Page and upstream samples are in `orchestrator/tests/fixtures/`. A new file in `web_intelligence/` also needs an entry in its `corpus-manifest.json` and in `EXPECTED_FIXTURE_FILES` of `orchestrator/tests/test_phase0_compatibility.py`.

Keep these degraded cases covered:

| Degraded case | Tests |
|---|---|
| Discovery fails | `test_discovery_unavailable_raises_dependency_error` and `test_engine_failure_without_results_is_provider_unavailable` in `orchestrator/tests/test_pipeline.py` |
| Every source rests | `test_search_while_every_source_rests_says_that_no_provider_is_available` in `orchestrator/tests/test_discovery_stage.py` |
| Some pages fail to load | `test_partial_failures_do_not_sink_batch` in `orchestrator/tests/test_crawl4ai_client.py`, `test_partial_crawl_and_dedup_counts_are_reported` in `orchestrator/tests/test_pipeline.py` |
| The chunking service fails for some pages | `test_search_keeps_the_page_beside_a_slow_a_refused_and_a_malformed_one` in `orchestrator/tests/test_chunk_stage.py` |
| The embedding server fails | `test_embedding_failure_surfaces_fallback_marker` in `semantic-chunking-service/tests/test_app.py`, `test_embedding_failure_falls_back_to_token_chunking` in `semantic-chunking-service/tests/test_cluster_semantic.py` |
| The reranker fails | `test_reranker_down_degrades_not_fails` and `test_partial_reranker_batch_failure_reports_stats_and_keeps_results` in `orchestrator/tests/test_pipeline.py` |
| A required setting is missing or blank | `test_missing_required_var_raises` and `test_blank_required_var_raises` in `orchestrator/tests/test_settings.py` |
| REST and MCP answer the same | `test_rest_mcp_parity_over_fake_dependency_cases` in `orchestrator/tests/test_mcp.py`, `test_proxy_tool_descriptors_match_orchestrator` in `thorondor_cli/tests/test_mcp_proxy.py` |

### Contracts

- `test_search_response_schema_matches_golden` in `orchestrator/tests/test_models.py` compares the JSON schema of `SearchResponse` with `orchestrator/tests/golden/search-response-schema.json`. A change to the response updates the golden file in the same commit.
- `orchestrator/tests/golden/search-v1-compatibility-contract.json` holds the request values, the required response fields and the enum values that `thorondor.search.v1` keeps. `orchestrator/tests/test_phase0_compatibility.py` fails when one of them is removed or changes type.
- A change to a tool changes the orchestrator and `thorondor-mcp` together. The tests `test_mcp_proxy_signatures_match_orchestrator`, `test_web_fetch_signature_matches_orchestrator` and `test_site_tool_signatures_match_orchestrator` in `thorondor_cli/tests/test_mcp_proxy.py` compare the signatures.
- Give no request field that lets a caller supply code, request headers, cookies, a regular expression or the address of a model server.
- Structured extraction stays an explicit choice of the caller, with bounded output, and is not part of a search ([Page fetch](../page-fetch/README.md)).

### Dependencies and locks

| File | Holds | Installed by |
|---|---|---|
| `requirements.txt` in `orchestrator/` and `semantic-chunking-service/` | The direct dependencies of the service at exact versions | Development environments on Windows |
| `requirements-dev.txt` in both folders | The direct test dependencies, without versions | Development environments on Windows |
| `requirements.lock` in both folders | The complete runtime set for Linux at exact versions | The service's `Dockerfile` |
| `requirements-dev.lock` in both folders | The runtime set and the test tools | The `test` and `mcp-conformance` jobs, the `validate` job of `publish-images`, and the SonarQube workflow |
| `pyproject.toml` | The dependencies of the `thorondor` package and its `dev` extra, which adds `pytest`, `respx` and `ruff` | `pip install -e .` and `uv tool install` |
| `uv.lock` | The resolved set of the `thorondor` package | No script and no workflow |

`python scripts/propose_updates.py update --proposal <file>` raises every version in these files at once, and the image digests with them ([update proposals](quality-checks.md#update-proposals)). It needs `httpx`, `packaging` and `uv` in its environment.

To change one dependency of a service:

1. Edit the version in `requirements.txt`, or the name in `requirements-dev.txt`.
2. Resolve the complete set again for Python 3.13 on Linux and write it to `requirements.lock` and `requirements-dev.lock`, with `uv pip compile` and the options in `COMPILE_OPTIONS` of `scripts/propose_updates.py`. Keep the runtime packages at the same version in both files. After a change to `pyproject.toml`, run `uv lock`.
3. Keep a package that both services use at one version: the `test` job installs both development locks into one environment.
4. Run `python scripts/check_requirement_locks.py`. It accepts only the forms that [Lock check](quality-checks.md#lock-check) lists.

`ssrf-proxy/proxy.py` uses only the standard library and has no requirement files. Decision 0902 in [Architectural decisions](#architectural-decisions) has the reason for the locks.

### Files copied into the configurator

The configurator deploys from copies inside its package. Change the source and the copy together.

| Source | Copy | What the release guard compares |
|---|---|---|
| `.env.example`, `.env.llamacpp.example`, `.env.production.example` | `env.example`, `env.llamacpp.example`, `env.production.example` in `thorondor_cli/templates/` | The files are identical |
| `docker-compose.llamacpp.yml` | `thorondor_cli/assets/docker-compose.llamacpp.yml` | The files are identical |
| `searxng/settings.yml`, `searxng/limiter.toml` | The same names in `thorondor_cli/assets/searxng/` | The files are identical |
| `docker-compose.yml` | `thorondor_cli/assets/docker-compose.yml` | Nothing. The guard checks only that the copy has no `build:` key and passes the [egress check](quality-checks.md#egress-check) |

The two base Compose files differ in three ways:

- The copy takes every image from a `THORONDOR_*_IMAGE` variable, where the source builds the first-party images, takes only SearXNG from its variable and pins the others.
- The copy mounts the SearXNG configuration read-only from the folder that `THORONDOR_SEARXNG_CONFIG_DIR` names.
- The source passes `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` to the orchestrator, and the copy does not.

Compare the two files by hand after a change to either: `git diff --no-index docker-compose.yml thorondor_cli/assets/docker-compose.yml`.

### Commits and pull requests

- Write a short, imperative subject, such as `Harden settings validation`.
- The author of a commit is the person responsible for it. Name no AI tool as author or co-author, and add no line that says a tool generated the text.
- An agent does not commit, amend or push without the authorization of the person it works for. The organization's agents follow the [shared agent policy](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/config/agents/global-AGENTS.md) (organization members only).
- Commit no secret. `.gitignore` excludes `.env`, `.env.llamacpp` and `.env.production`.
- A pull request states the change a user sees, the commands that ran, the assumptions that are not implemented, and the effect on licenses, models, configuration and deployment. [Proof Bundles and pull requests](../../agents/issue-tracker.md#proof-bundles-and-pull-requests) has its target branch and its closing lines.
- A pull request, an issue or a commit never describes a weakness that someone could exploit: follow the [security policy](../../../SECURITY.md#reporting-a-vulnerability).

## Architectural decisions

- [0900: Pipeline stages sit behind Protocol interfaces](../../adr/0900-pipeline-stages-behind-protocols.md)
- [0901: No source comes from Wigolo, Firecrawl, SearXNG or Crawl4AI](../../adr/0901-no-source-from-reference-projects.md)
- [0902: Services install complete dependency locks](../../adr/0902-complete-dependency-locks.md)
- [0903: SonarQube analyzes pushes to `dev` on the organization's own runner](../../adr/0903-sonarqube-on-dev.md)
- [0904: Code carries no explanatory comments](../../adr/0904-no-explanatory-comments.md)
- [0905: The release guard runs the documentation checker](../../adr/0905-release-guard-checks-documentation.md)
- [0906: The specification has one folder per area of behavior](../../adr/0906-capabilities-follow-behavior.md)
- [0907: Only the configurator has product contracts](../../adr/0907-contracts-only-for-the-configurator.md)
- [0908: Facts that the repository cannot check are on one dated page](../../adr/0908-uncheckable-facts-are-on-one-dated-page.md)
- [0909: Environment variables are described on one page](../../adr/0909-environment-variables-are-described-on-one-page.md)
- [0910: Shared private standards are linked only from the agent and engineering pages](../../adr/0910-private-standards-are-linked-from-two-places.md)
- [0911: Pages describe what the code does, and weaknesses are reported privately](../../adr/0911-pages-describe-what-the-code-does.md)
- [0912: Updates arrive as one weekly proposal](../../adr/0912-updates-arrive-as-one-weekly-proposal.md)
- [0913: A deployment proves itself over two days](../../adr/0913-a-deployment-proves-itself-over-two-days.md)
