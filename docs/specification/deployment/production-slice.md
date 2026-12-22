# Production slice
[Deployment](README.md) · [System specification](../README.md)

What `docker-compose.production.yml` runs, and what it expects from the host around it. Read this page before you deploy published images on a server or change that file.

The file is an image-only slice: it contains no `build:` section, publishes no host port and starts no model server. It attaches to a Docker network that another stack provides, and it expects the model servers and the callers there.

## Services

| Service | Image variable | Networks |
|---|---|---|
| `thorondor`, the orchestrator | `THORONDOR_ORCHESTRATOR_IMAGE` | `thorondor-internal`, `thorondor-crawl-control`, `app-network` |
| `thorondor-chunker` | `THORONDOR_CHUNKER_IMAGE` | `thorondor-internal`, `app-network` |
| `thorondor-egress-proxy` | `THORONDOR_EGRESS_PROXY_IMAGE` | `thorondor-internal`, `thorondor-egress` |
| `searxng` | `THORONDOR_SEARXNG_IMAGE` | `thorondor-internal`, `thorondor-egress` |
| `crawl4ai` | `THORONDOR_CRAWL4AI_IMAGE` | `thorondor-crawl-control`, `thorondor-crawl-egress` |

`app-network` is the name inside the file. `THORONDOR_APP_NETWORK` gives the name of the existing Docker network, which Compose does not create. [URL safety](../url-safety/README.md) describes the other networks.

## Flow

1. Create the network that `THORONDOR_APP_NETWORK` names, or start the stack that owns it.
2. Copy `.env.example` to `.env` and `.env.production.example` to `.env.production`. Set `SEARXNG_SECRET` and `CRAWL4AI_API_KEY` in `.env`, because no script generates them here.
3. Copy the folder `searxng/` to the host and set `THORONDOR_SEARXNG_CONFIG_DIR` to the copy. It is mounted read-only.
4. Set the three first-party images to digest references ([images and releases](images-and-releases.md)). When the host cannot pull from Docker Hub, copy the pinned SearXNG and Crawl4AI images to your own registry and set `THORONDOR_SEARXNG_IMAGE` and `THORONDOR_CRAWL4AI_IMAGE` to the copies.
5. Attach an embedding server and a reranker to the network, under the names in `EMBEDDING_ENDPOINT` and `RERANKER_ENDPOINT`. Their [contracts](model-servers.md#endpoint-contracts) are the same as in every stack.
6. Start the slice:

   ```
   docker compose --env-file .env --env-file .env.production -f docker-compose.production.yml up -d
   ```

A caller on the same network reaches the orchestrator at `http://thorondor:8080`. The name `thorondor` is in the default `MCP_ALLOWED_HOSTS`; another host name needs an entry there.

## Limits

- Every container on the shared network can call the orchestrator and the chunking service, and neither checks who calls. Attach only containers that you trust.
- The orchestrator is not on `thorondor-egress`. A model or chat endpoint must be reachable through the shared network.
- `.env.production` is loaded last. It repeats keys of `.env`, `CRAWLER_USER_AGENT` among them, and its value wins ([the full list](configuration.md#production-template)).
- `ORCHESTRATOR_HOST`, `ORCHESTRATOR_PORT`, `THORONDOR_TEI_IMAGE`, `EMBEDDING_MODEL_REVISION` and `RERANKER_MODEL_REVISION` have no effect in this file.
- The project name is `thorondor`, as in the other stacks, and its volume `thorondor-page-cache` has the same name as in the base stack.
- Run one replica of the orchestrator when crawl jobs are on ([site crawl](../site-crawl/README.md)).

## Decision

- [Production runs first-party images published by one workflow](../../adr/0801-published-first-party-images.md)
- [SearXNG reads its configuration from a mounted folder](../../adr/0811-searxng-configuration-mount.md)
