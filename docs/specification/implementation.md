# Implementation map

Source path → owning capability. `KB-MAP` fails when a path that a `source_areas` glob in `docs/knowledge-base.json` matches has no row here. The tests that cover a capability are in its `README.md` and in the [repository navigation map](../REPO_NAVIGATION_MAP.md).

| Source path | Capability |
|---|---|
| `orchestrator/pipeline.py` | [Search](search/README.md) |
| `orchestrator/discovery_stage.py` | [Search](search/README.md) |
| `orchestrator/source_schedule.py` | [Search](search/README.md) |
| `orchestrator/merge.py` | [Search](search/README.md) |
| `orchestrator/normalize.py` | [Search](search/README.md) |
| `orchestrator/selection.py` | [Search](search/README.md) |
| `orchestrator/prefilter.py` | [Search](search/README.md) |
| `orchestrator/text_tokens.py` | [Search](search/README.md) |
| `orchestrator/assembly.py` | [Search](search/README.md) |
| `orchestrator/content_dedup.py` | [Search](search/README.md) |
| `orchestrator/markdown_cleaner.py` | [Search](search/README.md) |
| `orchestrator/page_html.py` | [Search](search/README.md) |
| `orchestrator/evidence_quality.py` | [Search](search/README.md) |
| `orchestrator/evidence_metadata.py` | [Search](search/README.md) |
| `orchestrator/clients/planner.py` | [Search](search/README.md) |
| `orchestrator/clients/searxng_client.py` | [Search](search/README.md) |
| `orchestrator/clients/browser_discovery.py` | [Search](search/README.md) |
| `orchestrator/clients/chunker_client.py` | [Search](search/README.md) |
| `orchestrator/clients/reranker_client.py` | [Search](search/README.md) |
| `searxng` | [Search](search/README.md) |
| `orchestrator/fetch_pipeline.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/page_cache.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/diffing.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/target_watch.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/structured_extraction.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/schema_contract.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/schema_extraction.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/clients/crawl4ai_client.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/site_addresses.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/clients/structured_extractor.py` | [Page fetch](page-fetch/README.md) |
| `orchestrator/site_pipeline.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/crawl_policy.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/robots_policy.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/sitemap_policy.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/politeness.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/crawl_jobs.py` | [Site crawl](site-crawl/README.md) |
| `orchestrator/crawl_job_store.py` | [Site crawl](site-crawl/README.md) |
| `docker-compose.crawl-jobs-test.yml` | [Site crawl](site-crawl/README.md) |
| `scripts/test-crawl-jobs-compose.sh` | [Site crawl](site-crawl/README.md) |
| `semantic-chunking-service/chunking` | [Chunking](chunking/README.md) |
| `semantic-chunking-service/tests` | [Chunking](chunking/README.md) |
| `semantic-chunking-service/Dockerfile` | [Chunking](chunking/README.md) |
| `scripts/gen_cluster_semantic_golden.py` | [Chunking](chunking/README.md) |
| `orchestrator/url_safety.py` | [URL safety](url-safety/README.md) |
| `orchestrator/url_identity.py` | [URL safety](url-safety/README.md) |
| `ssrf-proxy` | [URL safety](url-safety/README.md) |
| `scripts/check_compose_egress.py` | [URL safety](url-safety/README.md) |
| `orchestrator/app.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/mcp_server.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/models.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/structured_models.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/outcome_codes.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/observability.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/resource_policy.py` | [Agent interface](agent-interface/README.md) |
| `orchestrator/mcp_conformance_profile.py` | [Agent interface](agent-interface/README.md) |
| `thorondor_contracts.py` | [Agent interface](agent-interface/README.md) |
| `thorondor_mcp.py` | [Agent interface](agent-interface/README.md) |
| `thorondor_cli/mcp_proxy.py` | [Agent interface](agent-interface/README.md) |
| `tools/mcp-conformance` | [Agent interface](agent-interface/README.md) |
| `scripts/evaluate_mcp_conformance.py` | [Agent interface](agent-interface/README.md) |
| `scripts/mcp_conformance_server.py` | [Agent interface](agent-interface/README.md) |
| `scripts/run_mcp_conformance.py` | [Agent interface](agent-interface/README.md) |
| `thorondor_cli/__init__.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/app.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/catalog.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/deploy.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/envfile.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/models.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/probe.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/project.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/secret.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/state.py` | [Configurator](configurator/README.md) |
| `thorondor_cli/assets` | [Configurator](configurator/README.md) |
| `thorondor_cli/harness` | [Configurator](configurator/README.md) |
| `thorondor_cli/templates` | [Configurator](configurator/README.md) |
| `thorondor_cli/tests` | [Configurator](configurator/README.md) |
| `thorondor_cli/tui` | [Configurator](configurator/README.md) |
| `scripts/install.sh` | [Configurator](configurator/README.md) |
| `scripts/install.ps1` | [Configurator](configurator/README.md) |
| `docker-compose.yml` | [Deployment](deployment/README.md) |
| `docker-compose.llamacpp.yml` | [Deployment](deployment/README.md) |
| `docker-compose.production.yml` | [Deployment](deployment/README.md) |
| `.env.example` | [Deployment](deployment/README.md) |
| `.env.llamacpp.example` | [Deployment](deployment/README.md) |
| `.env.production.example` | [Deployment](deployment/README.md) |
| `orchestrator/settings.py` | [Deployment](deployment/README.md) |
| `orchestrator/Dockerfile` | [Deployment](deployment/README.md) |
| `scripts/deploy.sh` | [Deployment](deployment/README.md) |
| `scripts/deploy.ps1` | [Deployment](deployment/README.md) |
| `scripts/deploy-llamacpp.sh` | [Deployment](deployment/README.md) |
| `scripts/deploy-llamacpp.ps1` | [Deployment](deployment/README.md) |
| `scripts/smoke.sh` | [Deployment](deployment/README.md) |
| `scripts/smoke.ps1` | [Deployment](deployment/README.md) |
| `orchestrator/discovery_check.py` | [Deployment](deployment/README.md) |
| `scripts/update-searxng.sh` | [Deployment](deployment/README.md) |
| `.github/workflows/publish-images.yml` | [Deployment](deployment/README.md) |
| `orchestrator/__init__.py` | [Engineering](engineering/README.md) |
| `orchestrator/clients/__init__.py` | [Engineering](engineering/README.md) |
| `orchestrator/fakes.py` | [Engineering](engineering/README.md) |
| `orchestrator/interfaces.py` | [Engineering](engineering/README.md) |
| `orchestrator/pipeline_seams.py` | [Engineering](engineering/README.md) |
| `orchestrator/types.py` | [Engineering](engineering/README.md) |
| `orchestrator/tests` | [Engineering](engineering/README.md) |
| `scripts/check-release-guard.sh` | [Engineering](engineering/README.md) |
| `scripts/check-release-guard.ps1` | [Engineering](engineering/README.md) |
| `scripts/check_requirement_locks.py` | [Engineering](engineering/README.md) |
| `scripts/endurance.py` | [Engineering](engineering/README.md) |
| `scripts/propose_updates.py` | [Engineering](engineering/README.md) |
| `scripts/sonar.ps1` | [Engineering](engineering/README.md) |
| `.github/workflows/propose-updates.yml` | [Engineering](engineering/README.md) |
| `.github/workflows/release-guard.yml` | [Engineering](engineering/README.md) |
| `.github/workflows/sonar.yml` | [Engineering](engineering/README.md) |
| `scripts/docs/**` | [Engineering](engineering/README.md) |
| `pyproject.toml` | [Engineering](engineering/README.md) |
| `uv.lock` | [Engineering](engineering/README.md) |
| `sonar-project.properties` | [Engineering](engineering/README.md) |
