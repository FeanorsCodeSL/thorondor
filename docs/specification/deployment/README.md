# Deployment
[System specification](../README.md)

How the Thorondor stack is configured, started, checked, released and upgraded. Read this page before you change a Compose file, an image reference, an environment variable, a deploy or smoke script, or a release. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- `docker-compose.yml`, `docker-compose.llamacpp.yml` and `docker-compose.production.yml`, their services, profiles, volumes and limits, `orchestrator/Dockerfile` and `.dockerignore`.
- The name, default and validation of every environment variable, and the settings loader of the orchestrator.
- The secrets: where they live, who creates them and how to replace one.
- The scripts `deploy`, `deploy-llamacpp` and `smoke`, each in PowerShell and in Bash.
- The image references, the workflow `publish-images`, and the checked facts about third-party images and models.
- The weekly update of SearXNG in a deployment: `scripts/update-searxng.sh` and `orchestrator/discovery_check.py`.

Other capabilities own what the stack does: [URL safety](../url-safety/README.md) the networks, [agent interface](../agent-interface/README.md) health, logging and what to put in front of the port before you open it, [configurator](../configurator/README.md) the project that the `thorondor` command manages, and [engineering](../engineering/README.md) the release guard.

## How it behaves

- [Compose stacks](compose-stacks.md): the base stack starts three services (`orchestrator`, `searxng`, `crawl4ai`) without a model server. The `llamacpp-models` profile in `docker-compose.llamacpp.yml` adds two local llama.cpp model servers, and the orchestrator starts when SearXNG and Crawl4AI are healthy.
- [Configuration](configuration.md): Compose passes the keys of the env files to the services that list them. The orchestrator checks its variables when it starts and stops on a value it does not accept.
- [Secrets](secrets.md): the deploy scripts create the two internal secrets in `.env`, which Git ignores.
- [Deploy scripts](deploy-scripts.md): a script prepares `.env` (and `.env.llamacpp` plus missing GGUF files when `llamacpp-models` is active), builds, starts, waits for `/health` and runs the smoke check. Both PowerShell and Bash default to `llamacpp-models`, support explicit BYO (`PROFILE=""`), and propagate Compose failures.
- [Smoke check](smoke-check.md): one live search must return passages, citations and `stats.reranked` `true`.
- [Model servers](model-servers.md): every model is an HTTP endpoint that the operator configures. The `llamacpp-models` profile needs two local model files.
- [Production slice](production-slice.md): published images only, no host port, and the model servers on an external network.
- [Images and releases](images-and-releases.md): third-party images are pinned by digest, and a version tag publishes `thorondor-orchestrator`.
- [Upgrades](upgrades.md): new keys first, then images. SearXNG updates itself when the scheduler of the host starts its script: the newest version is tried beside the running one with real questions, and the previous one returns when a search fails. Newer images and packages arrive as a weekly pull request that a person accepts.
- [Troubleshooting](troubleshooting.md): the usual reasons a stack does not start or a search is degraded.

## Where to change it

| Change | Start in |
|---|---|
| A service, port, volume, limit or profile | `docker-compose.yml`, then `docker-compose.production.yml` and `thorondor_cli/assets/docker-compose.yml` |
| A llama.cpp server option | `docker-compose.llamacpp.yml` and its copy in `thorondor_cli/assets/` |
| An environment variable of the orchestrator (chunking and embedding included) | `orchestrator/settings.py`, `.env.example`, `thorondor_cli/templates/env.example`, and the `environment` block of each Compose file |
| A deploy or smoke step | `scripts/deploy.ps1` and `scripts/deploy.sh`, or `scripts/deploy-llamacpp.*`, or `scripts/smoke.*`; change both platforms |
| A third-party image or model | The steps of [Upgrades](upgrades.md#change-a-third-party-image); the weekly [update proposals](../engineering/quality-checks.md#update-proposals) raise the images |
| How SearXNG updates itself: the steps, the way back, the lock and the log | `scripts/update-searxng.sh` |
| When a SearXNG version is accepted, or the question it is asked | `orchestrator/discovery_check.py` |
| The publication of images | `.github/workflows/publish-images.yml` |
| The content of the orchestrator image | `orchestrator/Dockerfile`, `.dockerignore` |

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Configuration](configuration.md) | `orchestrator/settings.py` | `orchestrator/tests/test_settings.py`, `orchestrator/tests/test_discovery_configuration.py` |
| [Compose stacks](compose-stacks.md) | `docker-compose.yml`, `docker-compose.llamacpp.yml`, `orchestrator/Dockerfile`, `.dockerignore` | `orchestrator/tests/test_settings.py`, `orchestrator/tests/test_compose_egress.py`, `orchestrator/tests/test_dockerfile_hygiene.py`, and the Compose renders of the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) |
| [Production slice](production-slice.md) | `docker-compose.production.yml`, `.env.production.example` | The same, and the release guard |
| [Model servers](model-servers.md) | `orchestrator/clients/reranker_client.py`, `orchestrator/chunking/embedding_client.py` | `orchestrator/tests/test_reranker_client.py`, `orchestrator/tests/test_embedding_client.py`, `thorondor_cli/tests/test_models.py` |
| [Secrets](secrets.md), [deploy scripts](deploy-scripts.md) and [smoke check](smoke-check.md) | `scripts/deploy.ps1`, `scripts/deploy.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/deploy-llamacpp.sh`, `scripts/smoke.ps1`, `scripts/smoke.sh` | `orchestrator/tests/test_smoke_scripts.py`, and the [full stack check](../../agents/verify.md#full-stack) |
| [Images and releases](images-and-releases.md) | `.github/workflows/publish-images.yml` | The release guard, `orchestrator/tests/test_compose_egress.py`, `thorondor_cli/tests/test_requirement_locks.py` |
| [Upgrades](upgrades.md) | `scripts/update-searxng.sh`, `orchestrator/discovery_check.py`, `scripts/propose_updates.py` | `thorondor_cli/tests/test_update_searxng.py`, `orchestrator/tests/test_discovery_check.py`, `thorondor_cli/tests/test_propose_updates.py` |

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| The orchestrator does not start without a required variable, and the error names it | Remove `MAX_URLS` from the environment and start it | `test_missing_required_var_raises` and `test_blank_required_var_raises` in `orchestrator/tests/test_settings.py` |
| An optional key may be blank and must be present | Start with a blank `SEARXNG_API_KEY`, then without the key | `test_optional_vars_must_exist_but_can_be_blank` in `orchestrator/tests/test_settings.py` |
| A limit outside its range is refused at the start | Set `MAX_URLS=21` | `test_invalid_resource_policy_rejected` in `orchestrator/tests/test_settings.py` |
| A limit in the template reaches the orchestrator in every stack | Render each Compose file and read the `environment` of the orchestrator | `test_compose_manifests_forward_resource_policy` in `orchestrator/tests/test_settings.py` |
| The orchestrator validates chunking strategy, DP limits and embedding settings at startup | Start it without `EMBEDDING_ENDPOINT` or with `CHUNKER_DEFAULT_STRATEGY_VERSION=cluster-semantic@1` | `test_missing_required_var_raises`, `test_invalid_resource_policy_rejected` and `test_shipped_stack_starts_orchestrator_with_embedding_limits_and_v2_strategy` in `orchestrator/tests/test_settings.py` |
| Crawl4AI runs from a digest, with its container limits | Run the release guard | `test_requires_digest_pinned_crawl4ai_image` and `test_requires_upstream_container_hardening` in `orchestrator/tests/test_compose_egress.py` |
| An update proposal changes every copy of an image digest | Run `scripts/propose_updates.py update` on a copy with an old digest and search for it | `test_every_copy_of_a_digest_changes_together` in `thorondor_cli/tests/test_propose_updates.py` |
| Every template names the same SearXNG digest, and every stack reads it | Search for `searxng/searxng@` in the templates and for `THORONDOR_SEARXNG_IMAGE` in the Compose files | `test_every_copy_of_the_searxng_image_names_the_same_digest` and `test_every_stack_reads_the_searxng_image_from_the_env_file` in `orchestrator/tests/test_discovery_configuration.py` |
| A SearXNG version is accepted only when two sources and half of those asked find matching pages | Run `python -m orchestrator.discovery_check --searxng-url http://searxng:8080` in the orchestrator container | `test_candidate_needs_two_sources_and_half_of_those_asked` and `test_candidate_with_off_topic_answers_is_refused` in `orchestrator/tests/test_discovery_check.py` |
| A refused SearXNG version changes nothing, and one that fails in the service gives way to the previous one | Run `scripts/update-searxng.sh` with sources that no engine has, and read the env file and the log | `test_candidate_that_does_not_pass_changes_nothing`, `test_new_version_that_fails_in_the_service_gives_way_to_the_old_one` and `test_new_version_that_does_not_start_gives_way_to_the_old_one` in `thorondor_cli/tests/test_update_searxng.py` |
| A SearXNG update that is stopped or killed leaves the previous version running or puts it back in the next run | Stop the script while the service is recreated, then start it again | `test_stopped_change_puts_the_old_version_back`, `test_run_after_a_killed_change_first_puts_the_old_version_back` and `test_service_that_a_killed_change_left_stopped_runs_again` in `thorondor_cli/tests/test_update_searxng.py` |
| The SearXNG update changes one line of the env file and prints no other value | Compare the env file before and after an update, and search the log for a secret | `test_newer_version_takes_over_after_both_checks`, `test_env_file_of_windows_keeps_its_line_endings` and `test_env_file_keeps_its_mode_and_owner` in `thorondor_cli/tests/test_update_searxng.py` |
| The shipped sources, pauses and rests are the designed ones | Load the settings from `.env.example` | `test_shipped_discovery_settings_are_the_designed_ones` in `orchestrator/tests/test_settings.py` |
| The orchestrator image ships only runtime modules and excludes test suites, fakes and scripts | Inspect `.dockerignore` and `orchestrator/Dockerfile` `COPY` inputs | `test_orchestrator_dockerfile_and_dockerignore_ship_only_runtime_files` in `orchestrator/tests/test_dockerfile_hygiene.py` |
| The orchestrator runtime image excludes `pip` and `ensurepip` | Inspect `orchestrator/Dockerfile` and run `pip` / `ensurepip` checks in the built image | `test_orchestrator_dockerfile_strips_pip_and_ensurepip_from_runtime_image` in `orchestrator/tests/test_dockerfile_hygiene.py` |
| A model file with another SHA-256 is not installed | Run `thorondor download-models` against a changed file | `test_download_model_rejects_checksum_mismatch_without_installing_file` in `thorondor_cli/tests/test_models.py` |

## Surface

A person or a pipeline with access to the Docker host uses these entry points. The HTTP routes of the running stack are in [agent interface](../agent-interface/README.md).

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `scripts/deploy.ps1`, `scripts/deploy.sh` | Access to Docker | Creates `.env` (and `.env.llamacpp` plus missing GGUF files via `thorondor --project-dir . download-models` when `llamacpp-models` is active) and secrets, builds the image, starts containers, sends a live search | Exit code `0` when `/health` is `ok` and the smoke check passes |
| `scripts/deploy-llamacpp.ps1`, `scripts/deploy-llamacpp.sh` | Access to Docker | The same for the `llamacpp-models` overlay | The same |
| `scripts/smoke.ps1`, `scripts/smoke.sh` | Access to Docker | Starts containers, sends one or two live searches | The request and response, and exit code `0` when every condition holds |
| `scripts/update-searxng.sh`, once a week by the scheduler of the host | Access to Docker, and write access to the env file | Pulls the newest SearXNG, starts a second container, sends one question to each source and up to two searches, changes the env file and recreates `searxng` | [Exit code](upgrades.md#exit-codes) `0`, `1` or `2`, and a log |
| `python -m orchestrator.discovery_check` in the orchestrator container, with `--searxng-url <address>` or `--service` | Access to Docker | Sends one question to each source that does not rest, or one search | One line for each check; exit code `0` passed, `3` failed, `4` fewer than two sources to ask |
| `docker-compose.yml` without a profile | Access to Docker | Three services (`orchestrator`, `searxng`, `crawl4ai`), one published port | Container state |
| `docker-compose.yml` with `docker-compose.llamacpp.yml` and the profile `llamacpp-models` | Access to Docker | Adds two llama.cpp servers (`embedding`, `reranker`), which read `models/` | Container state |
| `docker-compose.production.yml` | Access to Docker, and an existing network `THORONDOR_APP_NETWORK` | Three services (`thorondor`, `searxng`, `crawl4ai`) from published images, no published port | Container state |
| Workflow `publish-images`, on a tag `v*.*.*` | Permission to push a tag, and the repository owner's authorization | Pushes `thorondor-orchestrator`; creates or updates a GitHub release | Digest artifact |
| Workflow `publish-images`, by hand | Permission to run workflows, and the repository owner's authorization | Pushes `thorondor-orchestrator` under `image_tag`; a release only with `create_release` | Digest artifact |

## Architectural decisions

- [Third-party images and models are pinned](../../adr/0800-pinned-images-and-models.md)
- [Production runs first-party images published by one workflow](../../adr/0801-published-first-party-images.md)
- [Every environment key is explicit](../../adr/0802-explicit-environment-keys.md)
- [Model servers are operator endpoints with optional profiles](../../adr/0803-operator-model-endpoints.md)
- [The deploy and smoke scripts stay beside the dashboard](../../adr/0805-scripts-beside-the-dashboard.md)
- [Crawl4AI is an upstream image called over HTTP](../../adr/0806-crawl4ai-upstream-image.md)
- [The orchestrator runs under an init process](../../adr/0808-init-process.md)
- [First-party images run as a non-root user](../../adr/0809-non-root-images.md)
- [llama.cpp servers use a context of 8192 and CLS pooling](../../adr/0810-llamacpp-server-values.md)
- [SearXNG reads its configuration from a mounted folder](../../adr/0811-searxng-configuration-mount.md)
- [Embedding requests use batches of 64 texts, and a text has 30 seconds](../../adr/0812-embedding-batch-and-timeout.md)
- [Security fixes ship only in the next release](../../adr/0813-security-fixes-ship-in-the-next-release.md)
- [The README starts the llama.cpp stack built from source](../../adr/0814-readme-starts-the-llamacpp-stack-from-source.md)
- [A deployment updates SearXNG itself](../../adr/0815-a-deployment-updates-searxng-itself.md)
- [The stack uses the name servers of its host](../../adr/0816-the-stack-uses-the-name-servers-of-its-host.md)
- [The orchestrator has an explicit memory limit](../../adr/0817-orchestrator-has-a-memory-limit.md)
- [llama.cpp is the sole bundled model profile](../../adr/0818-llamacpp-is-the-sole-bundled-model-profile.md)

## Topics

- [Compose stacks](compose-stacks.md): files, services, start order, volumes and container limits.
- [Configuration](configuration.md): every environment variable, with its default, reader, validation and blank behavior.
- [Secrets](secrets.md): where secrets live, how they are generated and how to replace one.
- [Deploy scripts](deploy-scripts.md): the steps of `deploy` and `deploy-llamacpp` on both platforms.
- [Smoke check](smoke-check.md): what the live search proves.
- [Model servers](model-servers.md): endpoint contracts, your own servers, the two profiles and the model files.
- [Production slice](production-slice.md): the image-only stack and what it expects from its host.
- [Images and releases](images-and-releases.md): image references, tags and the workflow that publishes them.
- [Upgrades](upgrades.md): how to move a stack, a setting or an image to another version, let SearXNG update itself, accept an update proposal, and go back.
- [Troubleshooting](troubleshooting.md): symptom, cause and fix of common deployment failures.
- [Upstream components](upstream-components.md): checked facts about third-party images, models and Docker.
