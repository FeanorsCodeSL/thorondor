# Compose stacks
[Deployment](README.md) · [System specification](../README.md)

Which Compose file starts which services, in what order, with which volumes and limits. Read this page before you change a Compose file or a Dockerfile. The networks and their purpose belong to [URL safety](../url-safety/README.md).

## Files

| File | Images | Starts |
|---|---|---|
| `docker-compose.yml`, the base stack | Builds the three first-party images, pulls the others by digest | `orchestrator`, `chunker`, `egress-proxy`, `searxng` and `crawl4ai`; the profile `bundled-models` adds `embedding` and `reranker` |
| `docker-compose.llamacpp.yml`, an overlay on the base stack | `LLAMACPP_IMAGE` | The profile `llamacpp-models` starts `embedding` and `reranker` as llama.cpp servers |
| `docker-compose.production.yml` | Published images only | The [production slice](production-slice.md), without model servers |
| `thorondor_cli/assets/docker-compose.yml` | Published images only | The project the [configurator](../configurator/README.md) manages |

All four name their project `thorondor`. Two of them on one Docker host therefore act on the same containers and networks, unless `COMPOSE_PROJECT_NAME` or `docker compose -p` selects another project.

## Services of the base stack

| Service | Image | Port in the container | Health check |
|---|---|---|---|
| `orchestrator` | `orchestrator/Dockerfile` | `8080` | `/health` every 30 s, timeout 5 s, 3 retries |
| `chunker` | `semantic-chunking-service/Dockerfile` | `8000` | `/health`, the same intervals |
| `egress-proxy` | `ssrf-proxy/Dockerfile` | `8888` | none |
| `searxng` | `THORONDOR_SEARXNG_IMAGE`, a digest | `8080` | `/healthz`, the same intervals |
| `crawl4ai` | Digest in `docker-compose.yml` | `11235` | `/health` every 30 s, timeout 10 s, 3 retries, after 40 s |
| `embedding`, `reranker` | Digest in `docker-compose.yml`, or `LLAMACPP_IMAGE` | `80`, or `8080` with llama.cpp | none in Compose |

Only the orchestrator publishes a port, at `ORCHESTRATOR_HOST` and `ORCHESTRATOR_PORT`. The images carry the health checks of the first-party services; Compose defines those of `searxng` and `crawl4ai`.

While [SearXNG updates itself](upgrades.md#let-searxng-update-itself), a second container of `searxng` runs for a few minutes with the same networks and limits. It has a name of its own in the network, so the orchestrator keeps asking the first one.

## Flow

1. `docker compose build` builds the images of `orchestrator`, `chunker` and `egress-proxy`.
2. `docker compose up -d` starts every service except the orchestrator.
3. Compose waits until `searxng`, `crawl4ai` and `chunker` are healthy, and then starts the orchestrator.
4. The orchestrator answers `/health`. The answer covers its own process only, so it does not show whether the model servers are ready: Compose does not wait for them, and a search sent while they load a model is degraded.

`restart: unless-stopped` applies to every service.

## Commands without a script

Every `docker compose` command on a stack needs the same options: the env files, the Compose files and the profile.

| Stack | Options |
|---|---|
| Base stack with your own model servers | none; Compose reads `docker-compose.yml` and `.env` |
| Base stack with the bundled servers | `--profile bundled-models` |
| llama.cpp | `--env-file .env --env-file .env.llamacpp -f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models` |
| Production slice | `--env-file .env --env-file .env.production -f docker-compose.production.yml` |

Put them after `docker compose` and before `config -q`, `build`, `pull`, `up -d`, `ps`, `logs` or `down`.

## Volumes and mounts

| Source | Container path | Mode |
|---|---|---|
| Volume `thorondor-state` | `/var/lib/thorondor` in the orchestrator | Holds the [discovery state](../search/discovery-and-engines.md#state). `docker compose down` keeps it. `docker compose down -v` deletes it, and with it the memory of which search engine rests |
| `./searxng` | `/etc/searxng` in `searxng` | Read-write in the base stack; `THORONDOR_SEARXNG_CONFIG_DIR` read-only in the two image-only stacks |
| `./models` | `/models` in both llama.cpp servers | Read-only |

The container of `searxng` changes the owner of a writable configuration folder ([upstream components](upstream-components.md#searxng)), so the base stack can change the ownership of `searxng/` in the checkout on Linux.

## Container limits

| Service | Limit |
|---|---|
| `crawl4ai` | User `appuser`, read-only root filesystem with six `tmpfs` mounts and [no writable `~/.config`](../../adr/0241-pages-are-opened-with-the-reduced-browser.md), no Linux capabilities, `no-new-privileges`, at most 2,048 processes and threads, the memory limit `CRAWL4AI_MEM_LIMIT`, 1 GB of shared memory. Without a memory limit Crawl4AI judges its load by the memory of the host and opens no browser on a busy one. `scripts/check_compose_egress.py` checks all but the shared memory |
| `chunker` | Memory limit `CHUNKER_MEM_LIMIT`, for the similarity matrix of long texts |
| `orchestrator`, `chunker` | `init: true` runs an init process as PID 1 |
| First-party images | User `appuser` with ID `10001`; the release guard rejects a Dockerfile without `USER` |

No other service has a memory limit, the bundled model servers declare no GPU reservation, and no service mounts the Docker socket.

## Orchestrator image

`orchestrator/Dockerfile` builds from the repository root context with `.dockerignore` limiting the build context to runtime files. Both `.dockerignore` and the `COPY` allowlist in `orchestrator/Dockerfile` copy only `orchestrator/requirements.lock`, the runtime `orchestrator/*.py` modules (excluding `orchestrator/fakes.py`), `orchestrator/clients/*.py`, `thorondor_contracts.py`, `thorondor_mcp.py`, `thorondor_cli/__init__.py` and `thorondor_cli/mcp_proxy.py`. `orchestrator/tests/`, `orchestrator/tests/fixtures/`, `orchestrator/fakes.py` and `scripts/` (including `scripts/mcp_conformance_profile.py`) stay out of every image layer. `orchestrator/tests/test_dockerfile_hygiene.py` and `orchestrator/tests/test_mcp_stdio.py` verify these boundaries.

## Decision

- [The chunking service has a memory limit](../../adr/0807-chunker-memory-limit.md)
- [The orchestrator and the chunking service run under an init process](../../adr/0808-init-process.md)
- [First-party images run as a non-root user](../../adr/0809-non-root-images.md)
- [SearXNG reads its configuration from a mounted folder](../../adr/0811-searxng-configuration-mount.md)
