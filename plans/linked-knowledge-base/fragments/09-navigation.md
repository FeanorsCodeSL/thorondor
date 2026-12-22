# Navigation rows of ticket 09

## `docs/README.md`

| If you need to… | Start here |
|---|---|
| Start, check, upgrade or repair a stack | [Deployment](specification/deployment/README.md) |
| Look up an environment variable | [Configuration](specification/deployment/configuration.md) |

## `docs/REPO_NAVIGATION_MAP.md`

These rows replace the row "Change an environment variable, a Compose file, an image or a deploy script".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Add or change an environment variable | [Configuration](specification/deployment/configuration.md) | `.env.example`, `orchestrator/settings.py`, `semantic-chunking-service/chunking/settings.py`, `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`, `thorondor_cli/templates/env.example` | `orchestrator/tests/test_settings.py`, `semantic-chunking-service/tests/test_settings.py` |
| Change a Compose service, volume or limit | [Compose stacks](specification/deployment/compose-stacks.md) | `docker-compose.yml`, `docker-compose.llamacpp.yml`, `docker-compose.production.yml` | `orchestrator/tests/test_compose_egress.py`, the Compose renders of the [Gate 1 commands](agents/verify.md#gate-1-deterministic-checks-reference) |
| Change a deploy or smoke script | [Deploy scripts](specification/deployment/deploy-scripts.md), [smoke check](specification/deployment/smoke-check.md) | `scripts/deploy.ps1`, `scripts/deploy.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/deploy-llamacpp.sh`, `scripts/smoke.ps1`, `scripts/smoke.sh` | The [full stack check](agents/verify.md#full-stack) |
| Point the stack at other model servers | [Model servers](specification/deployment/model-servers.md) | `.env.example`, `docker-compose.llamacpp.yml` | `orchestrator/tests/test_reranker_client.py`, `semantic-chunking-service/tests/test_embedding_function.py` |
| Replace a third-party image or model | [Upgrades](specification/deployment/upgrades.md#change-a-third-party-image), [upstream components](specification/deployment/upstream-components.md) | `docker-compose.yml`, `.env.example`, `.env.production.example`, `.env.llamacpp.example`, `thorondor_cli/models.py` | The release guard, `orchestrator/tests/test_compose_egress.py` |
| Publish first-party images | [Images and releases](specification/deployment/images-and-releases.md) | `.github/workflows/publish-images.yml` | The release guard |

## `docs/specification/README.md`

In the journey "A person starts the stack and connects an agent", step 2:

2. A [deploy script](deployment/deploy-scripts.md) starts the Compose stack, waits until `/health` is `ok` and runs the [smoke check](deployment/smoke-check.md).

The capability row stays as it is:

| Capability | Owns |
|---|---|
| [Deployment](deployment/README.md) | The Compose stacks, images, environment variables, deploy and smoke scripts, and releases |

## `docs/specification/implementation.md`

No new row. Every source path of the ticket is listed.

## `docs/specification/references.md`

| Question | Material |
|---|---|
| What does an environment variable do, and what is its default? | [Configuration](deployment/configuration.md) |
| Which third-party version runs, for which platforms, and what was checked about it? | [Upstream components](deployment/upstream-components.md) |
| What must a model server speak? | [Model servers](deployment/model-servers.md#endpoint-contracts) |
| Why does a stack not start, or why is a search degraded? | [Troubleshooting](deployment/troubleshooting.md) |

## `docs/adr/README.md`

Under `## Deployment`:

- [Third-party images and models are pinned](0800-pinned-images-and-models.md)
- [Production runs first-party images published by one workflow](0801-published-first-party-images.md)
- [Every environment key is explicit](0802-explicit-environment-keys.md)
- [Model servers are operator endpoints with optional profiles](0803-operator-model-endpoints.md)
- [llama.cpp servers are an alternative to the bundled servers](0804-llamacpp-profile.md)
- [The deploy and smoke scripts stay beside the dashboard](0805-scripts-beside-the-dashboard.md)
- [Crawl4AI is an upstream image called over HTTP](0806-crawl4ai-upstream-image.md)
- [The chunking service has a memory limit](0807-chunker-memory-limit.md)
- [The orchestrator and the chunking service run under an init process](0808-init-process.md)
- [First-party images run as a non-root user](0809-non-root-images.md)
- [llama.cpp servers use a context of 8192 and CLS pooling](0810-llamacpp-server-values.md)
- [SearXNG reads its configuration from a mounted folder](0811-searxng-configuration-mount.md)

## `docs/specification/stories.md`

No row. Deployment has no product contract.
