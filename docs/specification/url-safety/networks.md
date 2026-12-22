# Networks
[URL safety](README.md) · [System specification](../README.md)

Which networks each container joins, in every Compose file. This page owns the network topology, the isolation of the crawler and the published ports. Read it before you add a service, a network or a port.

## Local stacks

`docker-compose.yml` and the file of a managed project, `thorondor_cli/assets/docker-compose.yml`, define the same networks and members. `docker-compose.llamacpp.yml` changes no network.

| Network | `internal: true` | Members |
|---|---|---|
| `internal` | Yes | `orchestrator`, `chunker`, `searxng`, `egress-proxy`, `embedding`, `reranker` |
| `egress` | No | `orchestrator`, `searxng`, `egress-proxy`, `embedding`, `reranker` |
| `crawl-control` | Yes | `orchestrator`, `crawl4ai` |
| `crawl-egress` | No | `crawl4ai` |

`embedding` and `reranker` exist only with the profile `bundled-models` or `llamacpp-models`. The generated overlay `docker-compose.host-endpoints.yml` adds `chunker` to `egress`, so that it can reach an embedding endpoint outside the stack; the [Configurator](../configurator/README.md) owns when it is written.

## Production slice

`docker-compose.production.yml` contains no model server. It joins an external network, which must exist, and expects the model services there.

| Network | `internal: true` | Members |
|---|---|---|
| `thorondor-internal` | Yes | `thorondor`, `thorondor-chunker`, `searxng`, `thorondor-egress-proxy` |
| `thorondor-egress` | No | `searxng`, `thorondor-egress-proxy` |
| `thorondor-crawl-control` | Yes | `thorondor`, `crawl4ai` |
| `thorondor-crawl-egress` | No | `crawl4ai` |
| `app-network`, external, with the name in `THORONDOR_APP_NETWORK` | Set by its owner | `thorondor`, `thorondor-chunker` |

`docker-compose.crawl-jobs-test.yml` runs its one container with `network_mode: none`.

## The crawler

1. The orchestrator calls the Crawl4AI API at `CRAWL4AI_URL` over the control network. The orchestrator is the only other member of that network.
2. Crawl4AI reaches target sites over its egress network, which has no other member. `gw_priority: 1` on that attachment makes it the default gateway of the container.
3. `CRAWL4AI_ALLOW_INTERNAL_URLS` is `false` in every environment template, and no Compose file gives Crawl4AI a proxy variable. What Crawl4AI does with these settings is a fact of the upstream image, and [Deployment](../deployment/README.md) owns it.

The [Compose egress check](compose-egress-check.md) verifies these rules. A Compose file of your own needs the same two networks, the same gateway priority, the same setting and no proxy variable.

## Provider egress

SearXNG joins the egress network because it queries the search engines itself. In the local stacks the orchestrator and the model servers join it as well. In the production slice the orchestrator and the chunker reach the model services over the external network.

## Published ports

| Stack | Published port |
|---|---|
| Local stacks | `ORCHESTRATOR_HOST`:`ORCHESTRATOR_PORT` to port `8080` of `orchestrator` |
| Production slice | None; `thorondor` exposes port `8080` to its networks |

[Deployment](../deployment/README.md) owns the defaults of these variables and the Docker versions that `gw_priority` needs.

## Decision

- [Let Crawl4AI's own proxy make the target connections](../../adr/0512-let-crawl4ai-make-the-target-connections.md)
- [Give the crawler a control network and an egress network of its own](../../adr/0513-give-the-crawler-two-networks-of-its-own.md)
- [Set the gateway priority on the crawler's egress network](../../adr/0514-set-the-gateway-priority-on-the-crawler-egress-network.md)
- [Separate provider egress from crawler egress](../../adr/0515-separate-provider-egress-from-crawler-egress.md)
- [Attach the orchestrator to the egress network](../../adr/0516-attach-the-orchestrator-to-the-egress-network.md)
