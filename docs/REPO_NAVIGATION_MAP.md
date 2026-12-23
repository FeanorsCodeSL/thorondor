# Repository navigation map

Task → the guide to read, the source to change and the tests that prove it, grouped by capability. [implementation.md](specification/implementation.md) maps every source path to its capability, and the `README.md` of a capability lists all of its topics.

## Search

Capability: [Search](specification/search/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change how a query becomes ranked, cited passages | [Search](specification/search/README.md) | `orchestrator/pipeline.py` and the files its table `Where to change it` names | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_investigation_flow.py` |
| Change how a query is split into sub-queries | [Query planning](specification/search/query-planning.md) | `orchestrator/clients/planner.py` | `orchestrator/tests/test_planner.py` |
| Change the search engines, or what is read from SearXNG | [Discovery and engines](specification/search/discovery-and-engines.md) | `searxng/settings.yml` and its copy `thorondor_cli/assets/searxng/settings.yml`, `orchestrator/clients/searxng_client.py`, `orchestrator/merge.py`, `orchestrator/normalize.py` | `orchestrator/tests/test_searxng_client.py`, `orchestrator/tests/test_discovery_configuration.py`, `orchestrator/tests/test_merge.py`, the release guard |
| Change the pause, the rest or the allowance of a source, or how the state is kept | [Discovery and engines](specification/search/discovery-and-engines.md#schedule) | `orchestrator/source_schedule.py` | `orchestrator/tests/test_source_schedule.py` |
| Change the steps of discovery, when it has enough URLs, or the off-topic rule | [Discovery and engines](specification/search/discovery-and-engines.md#flow) | `orchestrator/discovery_stage.py` | `orchestrator/tests/test_discovery_stage.py` |
| Change when DuckDuckGo is opened in the browser, or what is read from its result page | [Browser backup](specification/search/browser-backup.md) | `orchestrator/clients/browser_discovery.py`, `orchestrator/discovery_stage.py` | `orchestrator/tests/test_browser_discovery.py`, `orchestrator/tests/test_browser_backup.py` |
| Change which URLs a search reads | [URL selection](specification/search/url-selection.md) | `orchestrator/selection.py`, `orchestrator/text_tokens.py` | `orchestrator/tests/test_selection.py`, `orchestrator/tests/test_text_tokens.py` |
| Change the text that a search cites | [Cleaning and deduplication](specification/search/cleaning-and-deduplication.md) | `orchestrator/markdown_cleaner.py`, `orchestrator/page_html.py`, `orchestrator/content_dedup.py` | `orchestrator/tests/test_page_text.py`, `orchestrator/tests/test_markdown_cleaner.py`, `orchestrator/tests/test_content_dedup.py` |
| Change the title, dates or author of a citation | [Citation metadata](specification/search/citation-metadata.md) | `orchestrator/evidence_metadata.py` | `orchestrator/tests/test_evidence_metadata.py` |
| Change the pre-filter, the reranker or the relevance floor | [Passage selection and reranking](specification/search/passage-selection-and-reranking.md) | `orchestrator/prefilter.py`, `orchestrator/text_tokens.py`, `orchestrator/clients/reranker_client.py`, `orchestrator/evidence_quality.py` | `orchestrator/tests/test_prefilter.py`, `orchestrator/tests/test_text_tokens.py`, `orchestrator/tests/test_reranker_client.py`, `orchestrator/tests/test_evidence_quality.py` |
| Change Unicode/CJK lexical terms or token spans | [URL selection](specification/search/url-selection.md#limits), [Passage selection and reranking](specification/search/passage-selection-and-reranking.md#pre-filter-score) | `orchestrator/text_tokens.py` | `orchestrator/tests/test_text_tokens.py` |
| Change the token budget, the citations or a limit of the response | [Response assembly](specification/search/response-assembly.md) | `orchestrator/assembly.py`, `orchestrator/pipeline.py` | `orchestrator/tests/test_assembly.py`, `orchestrator/tests/test_pipeline.py` |
| Change an evidence ID or the offsets of a passage | [Evidence identity](specification/search/evidence-identity.md) | `orchestrator/clients/chunker_client.py`, `orchestrator/url_identity.py`, `semantic-chunking-service/chunking/app.py` | `orchestrator/tests/test_chunker_client.py`, `orchestrator/tests/test_url_identity.py`, `semantic-chunking-service/tests/test_app.py` |
| Change what a search does when a service fails | [Degraded modes](specification/search/degraded-modes.md) | `orchestrator/pipeline.py`, `orchestrator/discovery_stage.py`, `orchestrator/clients/` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_discovery_stage.py`, `orchestrator/tests/test_browser_backup.py`, `orchestrator/tests/test_chunk_stage.py` |

## Page fetch

Capability: [Page fetch](specification/page-fetch/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a fetch outcome, a content limit, or the request to Crawl4AI and its identity | [Fetch outcomes](specification/page-fetch/fetch-outcomes.md), [Crawl4AI client](specification/page-fetch/crawl4ai-client.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_request_identity.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| Change which pages are read at a machine-readable address, or the text built from the answer | [Machine-readable addresses](specification/page-fetch/crawl4ai-client.md#machine-readable-addresses) | `orchestrator/site_addresses.py`, `orchestrator/clients/crawl4ai_client.py` | `orchestrator/tests/test_site_addresses.py`, `orchestrator/tests/test_site_api.py` |
| Change structured output or schema extraction | [Structured formats](specification/page-fetch/structured-formats.md), [Schema extraction](specification/page-fetch/schema-extraction.md) | `orchestrator/structured_extraction.py`, `orchestrator/schema_contract.py`, `orchestrator/schema_extraction.py`, `orchestrator/clients/structured_extractor.py` | `orchestrator/tests/test_structured_extraction.py`, `orchestrator/tests/test_schema_contract.py`, `orchestrator/tests/test_structured_extractor_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| Change the page cache or its maintenance command | [Page cache](specification/page-fetch/page-cache.md), [Cache maintenance command](specification/page-fetch/cache-maintenance.md) | `orchestrator/page_cache.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_page_cache.py` |
| Change how a page change or a target watch is decided | [Change detection](specification/page-fetch/change-detection.md), [Target watches](specification/page-fetch/target-watches.md) | `orchestrator/diffing.py`, `orchestrator/target_watch.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_bounded_diff.py`, `orchestrator/tests/test_target_watch.py`, `orchestrator/tests/test_page_cache.py` |

## Site crawl

Capability: [Site crawl](specification/site-crawl/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change the traversal, the limits or the outcome of a site map or crawl | [Site map](specification/site-crawl/site-map.md), [Bounded crawl](specification/site-crawl/bounded-crawl.md) | `orchestrator/site_pipeline.py` | `orchestrator/tests/test_site_pipeline.py`, `orchestrator/tests/test_site_search.py` |
| Change which URLs a crawl may fetch | [Crawl scope](specification/site-crawl/crawl-scope.md) | `orchestrator/crawl_policy.py` | `orchestrator/tests/test_crawl_policy.py` |
| Change how robots files or sitemaps are read, or how requests to a host are spaced | [Robots policy](specification/site-crawl/robots-policy.md), [Sitemaps](specification/site-crawl/sitemaps.md), [Politeness](specification/site-crawl/politeness.md) | `orchestrator/robots_policy.py`, `orchestrator/sitemap_policy.py`, `orchestrator/politeness.py` | `orchestrator/tests/test_robots_policy.py`, `orchestrator/tests/test_sitemap_policy.py`, `orchestrator/tests/test_politeness.py` |
| Change a crawl job, its storage or its recovery | [Crawl jobs](specification/site-crawl/crawl-jobs.md), [Job storage and recovery](specification/site-crawl/job-storage-and-recovery.md) | `orchestrator/crawl_jobs.py`, `orchestrator/crawl_job_store.py` | `orchestrator/tests/test_crawl_jobs.py`, `orchestrator/tests/test_crawl_job_api.py`, `scripts/test-crawl-jobs-compose.sh` |

## Chunking

Capability: [Chunking](specification/chunking/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change how text is split into chunks, or a fallback | [Semantic grouping](specification/chunking/semantic-grouping.md), [Fallbacks](specification/chunking/fallbacks.md) | `semantic-chunking-service/chunking/cluster_semantic.py`, `semantic-chunking-service/chunking/recursive_splitter.py` | `semantic-chunking-service/tests/test_cluster_semantic.py`, `semantic-chunking-service/tests/test_recursive_splitter.py`, `semantic-chunking-service/tests/test_parity.py` |
| Change the contract of `POST /chunk` | [Chunk request and response](specification/chunking/chunk-request-and-response.md) | `semantic-chunking-service/chunking/app.py`, `semantic-chunking-service/chunking/models.py` | `semantic-chunking-service/tests/test_app.py`, `orchestrator/tests/test_chunker_client.py` |
| Add a strategy version or regenerate the golden files | [Strategy versions and golden files](specification/chunking/strategy-versions-and-golden-files.md) | `semantic-chunking-service/chunking/strategies.py`, `scripts/gen_cluster_semantic_golden.py` | `semantic-chunking-service/tests/test_parity.py` |
| Connect another embedding server | [Embedding requests](specification/chunking/embedding-requests.md) | `semantic-chunking-service/chunking/embedding_function.py` | `semantic-chunking-service/tests/test_embedding_function.py` |

## URL safety

Capability: [URL safety](specification/url-safety/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change which addresses are refused | [Address policy](specification/url-safety/address-policy.md) | `orchestrator/url_safety.py`, `ssrf-proxy/proxy.py` | `orchestrator/tests/test_url_safety_async.py`, `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_ssrf_proxy.py` |
| Change a domain allowlist or blocklist rule | [Domain lists](specification/url-safety/domain-lists.md) | `orchestrator/pipeline_seams.py`, `orchestrator/selection.py` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_selection.py` |
| Change what happens after a redirect | [Final-URL check](specification/url-safety/final-url-check.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/site_pipeline.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_site_pipeline.py`, `orchestrator/tests/test_page_cache.py` |
| Change how two URLs are compared | [URL identity](specification/url-safety/url-identity.md) | `orchestrator/url_identity.py` | `orchestrator/tests/test_url_identity.py`, `orchestrator/tests/test_crawl_policy.py` |
| Change a network, or the container of the crawler | [Networks](specification/url-safety/networks.md), [Compose egress check](specification/url-safety/compose-egress-check.md) | `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`, `scripts/check_compose_egress.py` | `orchestrator/tests/test_compose_egress.py`, the release guard |
| Change the egress proxy | [Egress proxy](specification/url-safety/egress-proxy.md) | `ssrf-proxy/proxy.py`, `ssrf-proxy/Dockerfile` | `orchestrator/tests/test_ssrf_proxy.py` |

## Agent interface

Capability: [Agent interface](specification/agent-interface/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a REST route, a status code or an error body | [REST routes](specification/agent-interface/rest-routes.md), [Errors and status codes](specification/agent-interface/errors-and-status-codes.md) | `orchestrator/app.py` | `orchestrator/tests/test_app_rest.py`, `orchestrator/tests/test_crawl_job_api.py` |
| Change a field, a default or a limit of a request or response | [Request fields](specification/agent-interface/request-fields.md) and the response pages of [Agent interface](specification/agent-interface/README.md#topics) | `orchestrator/models.py`, `orchestrator/structured_models.py`, `thorondor_contracts.py` | `orchestrator/tests/test_models.py`, `orchestrator/tests/test_phase0_compatibility.py`, `thorondor_cli/tests/test_mcp_proxy.py` |
| Add or change an outcome code | [Outcome codes](specification/agent-interface/outcome-codes.md) | `orchestrator/models.py`, `orchestrator/outcome_codes.py` | `orchestrator/tests/test_outcome_codes.py` |
| Change an MCP tool or its result | [MCP tools](specification/agent-interface/mcp-tools.md) | `orchestrator/mcp_server.py`, `thorondor_mcp.py`, `thorondor_cli/mcp_proxy.py` | `orchestrator/tests/test_mcp.py`, `thorondor_cli/tests/test_mcp_proxy.py` |
| Change how `/mcp` or a stdio route speaks the protocol | [MCP protocol](specification/agent-interface/mcp-protocol.md), [Stdio routes](specification/agent-interface/stdio-routes.md) | `orchestrator/app.py`, `orchestrator/mcp_server.py`, `thorondor_cli/mcp_proxy.py` | `orchestrator/tests/test_mcp_wire.py`, `orchestrator/tests/test_mcp_stdio.py`, `thorondor_cli/tests/test_mcp_proxy_wire.py` |
| Change a byte limit, the slots, a deadline or cancellation | [Request limits](specification/agent-interface/request-limits.md) | `orchestrator/resource_policy.py`, `orchestrator/app.py`, `thorondor_cli/mcp_proxy.py` | `orchestrator/tests/test_resource_policy.py`, `orchestrator/tests/test_admission_wait.py`, `orchestrator/tests/test_app_rest.py`, `thorondor_cli/tests/test_mcp_proxy.py` |
| Change a log line or the request ID | [Logging and request IDs](specification/agent-interface/logging-and-request-ids.md) | `orchestrator/observability.py` | `orchestrator/tests/test_observability.py` |
| Run or change the MCP conformance check | [MCP conformance](specification/agent-interface/mcp-conformance.md) | `tools/mcp-conformance/`, `scripts/run_mcp_conformance.py`, `scripts/evaluate_mcp_conformance.py`, `orchestrator/mcp_conformance_profile.py` | `orchestrator/tests/test_mcp_conformance_profile.py` |

## Configurator

Capability: [Configurator](specification/configurator/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a command, an option or an install script | [Configurator](specification/configurator/README.md#commands-and-options), [Installation and removal](specification/configurator/installation-and-removal.md) | `thorondor_cli/app.py`, `scripts/install.sh`, `scripts/install.ps1` | `thorondor_cli/tests/test_app_cli.py` |
| Change the project folder, its packaged files or the images they select | [Managed project](specification/configurator/managed-project.md) | `thorondor_cli/project.py`, `thorondor_cli/assets/`, `thorondor_cli/templates/` | `thorondor_cli/tests/test_project.py`, the release guard |
| Change the home screen or its keys | [Dashboard](specification/configurator/dashboard.md) | `thorondor_cli/tui/app.py`, `thorondor_cli/tui/screens/dashboard.py`, `thorondor_cli/tui/screens/navigation.py` | `thorondor_cli/tests/test_tui_dashboard.py` |
| Change a check, the `Validate` screen or `thorondor doctor` | [Configuration checks](specification/configurator/configuration-checks.md) | `thorondor_cli/state.py`, `thorondor_cli/tui/screens/validate.py`, `thorondor_cli/app.py` | `thorondor_cli/tests/test_tui_state.py` |
| Change what a save writes to `.env` | [Settings files](specification/configurator/settings-files.md) | `thorondor_cli/envfile.py`, `thorondor_cli/state.py`, `thorondor_cli/secret.py`, `thorondor_cli/tui/screens/search_settings.py` | `thorondor_cli/tests/test_envfile.py`, `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_secret.py` |
| Change a model mode or the model download | [Model modes](specification/configurator/model-modes.md), [Model download](specification/configurator/model-download.md) | `thorondor_cli/state.py`, `thorondor_cli/models.py`, `thorondor_cli/tui/screens/model_mode.py` | `thorondor_cli/tests/test_models.py`, `thorondor_cli/tests/test_tui_forms.py`, `thorondor_cli/tests/test_tui_state.py` |
| Change the `Endpoints` screen, the connection test or the host overlay | [Endpoints and host overlay](specification/configurator/endpoints-and-host-overlay.md) | `thorondor_cli/tui/screens/endpoint_form.py`, `thorondor_cli/probe.py`, `thorondor_cli/state.py` | `thorondor_cli/tests/test_probe.py`, `thorondor_cli/tests/test_tui_state.py`, `thorondor_cli/tests/test_tui_forms.py` |
| Change the deployment that the dashboard runs | [Deployment from the dashboard](specification/configurator/stack-deployment.md) | `thorondor_cli/deploy.py`, `thorondor_cli/tui/screens/deploy.py` | `thorondor_cli/tests/test_deploy.py` |
| Change what is written for an agent client | [Agent client wiring](specification/configurator/agent-client-wiring.md) | `thorondor_cli/harness/`, `thorondor_cli/tui/screens/harness.py` | `thorondor_cli/tests/test_harness.py`, `thorondor_cli/tests/test_tui_forms.py` |

## Deployment

Capability: [Deployment](specification/deployment/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Add or change an environment variable | [Configuration](specification/deployment/configuration.md) | `.env.example`, `orchestrator/settings.py`, `semantic-chunking-service/chunking/settings.py`, `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`, `thorondor_cli/templates/env.example` | `orchestrator/tests/test_settings.py`, `semantic-chunking-service/tests/test_settings.py` |
| Change a Compose service, volume or limit | [Compose stacks](specification/deployment/compose-stacks.md) | `docker-compose.yml`, `docker-compose.llamacpp.yml`, `docker-compose.production.yml` | `orchestrator/tests/test_compose_egress.py`, the Compose renders of the [Gate 1 commands](agents/verify.md#gate-1-deterministic-checks-reference) |
| Change a deploy or smoke script | [Deploy scripts](specification/deployment/deploy-scripts.md), [smoke check](specification/deployment/smoke-check.md) | `scripts/deploy.ps1`, `scripts/deploy.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/deploy-llamacpp.sh`, `scripts/smoke.ps1`, `scripts/smoke.sh` | The [full stack check](agents/verify.md#full-stack) |
| Point the stack at other model servers | [Model servers](specification/deployment/model-servers.md) | `.env.example`, `docker-compose.llamacpp.yml` | `orchestrator/tests/test_reranker_client.py`, `semantic-chunking-service/tests/test_embedding_function.py` |
| Replace a third-party image or model | [Upgrades](specification/deployment/upgrades.md#change-a-third-party-image), [upstream components](specification/deployment/upstream-components.md) | `docker-compose.yml`, `.env.example`, `.env.production.example`, `.env.llamacpp.example`, `thorondor_cli/models.py` | The release guard, `orchestrator/tests/test_compose_egress.py` |
| Change how SearXNG updates itself, or when a new version is accepted | [Upgrades](specification/deployment/upgrades.md#let-searxng-update-itself) | `scripts/update-searxng.sh`, `orchestrator/discovery_check.py` | `thorondor_cli/tests/test_update_searxng.py`, `orchestrator/tests/test_discovery_check.py` |
| Publish first-party images | [Images and releases](specification/deployment/images-and-releases.md) | `.github/workflows/publish-images.yml` | The release guard |

## Engineering

Capability: [Engineering](specification/engineering/README.md).

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a convention, a pipeline seam or a shared test fake | [Engineering](specification/engineering/README.md) | `orchestrator/interfaces.py`, `orchestrator/pipeline_seams.py`, `orchestrator/types.py`, `orchestrator/fakes.py` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_settings.py`, `orchestrator/tests/test_mcp.py` |
| Change a quality check or a workflow | [Quality checks](specification/engineering/quality-checks.md) | `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1`, `scripts/check_requirement_locks.py`, `scripts/sonar.ps1`, `.github/workflows/release-guard.yml`, `.github/workflows/sonar.yml` | `thorondor_cli/tests/test_requirement_locks.py`, `orchestrator/tests/test_compose_egress.py`, both release guards |
| Change a dependency | [Dependencies and locks](specification/engineering/README.md#dependencies-and-locks) | `orchestrator/requirements.txt`, `semantic-chunking-service/requirements.txt` and the lock files beside them, `pyproject.toml` | `thorondor_cli/tests/test_requirement_locks.py`, `python scripts/check_requirement_locks.py` |
| Run or change the two-day check of a deployment | [Endurance check](agents/verify.md#endurance-check) | `scripts/endurance.py` | `thorondor_cli/tests/test_endurance.py` |
| Change what the weekly update proposal raises, lists or publishes | [Update proposals](specification/engineering/quality-checks.md#update-proposals) | `scripts/propose_updates.py`, `.github/workflows/propose-updates.yml` | `thorondor_cli/tests/test_propose_updates.py` |

## Documentation

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change the documentation or its check | [Documentation governance](DOCUMENTATION_GOVERNANCE.md) | `docs/`, `docs/knowledge-base.json`, `scripts/docs/check_knowledge_base.py` | `python scripts/docs/check_knowledge_base.py` |
