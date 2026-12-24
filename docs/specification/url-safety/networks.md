# Networks
[URL safety](README.md) · [System specification](../README.md)

Which networks each container joins, in every Compose file. This page owns the network topology, the isolation of the crawler and the published ports. Read it before you add a service, a network or a port.

## Local stacks

`docker-compose.yml` and the file of a managed project, `thorondor_cli/assets/docker-compose.yml`, define the same networks and members. `docker-compose.llamacpp.yml` attaches `embedding` and `reranker` to `internal` only.

| Network | `internal: true` | Members |
|---|---|---|
| `internal` | Yes | `orchestrator`, `searxng`, and under `llamacpp-models` also `embedding` and `reranker` |
| `egress` | No | `orchestrator`, `searxng` |
| `crawl-control` | Yes | `orchestrator`, `crawl4ai` |
| `crawl-egress` | No | `crawl4ai` |

`embedding` and `reranker` exist only with `docker-compose.llamacpp.yml` and the profile `llamacpp-models`. The generated overlay `docker-compose.host-endpoints.yml` maps `host.docker.internal` to `host-gateway` on `orchestrator` without changing networks; the [Configurator](../configurator/README.md) owns when it is written.

## Production slice

`docker-compose.production.yml` contains no model server. It joins an external network, which must exist, and expects the model services there.

| Network | `internal: true` | Members |
|---|---|---|
| `thorondor-internal` | Yes | `thorondor`, `searxng` |
| `thorondor-egress` | No | `searxng` |
| `thorondor-crawl-control` | Yes | `thorondor`, `crawl4ai` |
| `thorondor-crawl-egress` | No | `crawl4ai` |
| `app-network`, external, with the name in `THORONDOR_APP_NETWORK` | Must be `false` on the host so `thorondor` can resolve DNS | `thorondor` |

Because Compose YAML cannot inspect an external network's host attributes, verify on the Docker host that `THORONDOR_APP_NETWORK` is not internal and that `thorondor` can resolve external DNS for URL safety checks:

```sh
docker network inspect "$THORONDOR_APP_NETWORK" --format '{{.Internal}}'
docker compose --env-file .env --env-file .env.production -f docker-compose.production.yml exec -T thorondor python -c "import socket; print(socket.getaddrinfo('example.com', 443)[0][4][0])"
```

The first command must print `false` and the second must resolve a public IP address; otherwise every target URL fails closed during address checks.

## The crawler

1. The orchestrator calls the Crawl4AI API at `CRAWL4AI_URL` over the control network. The orchestrator is the only other member of that network.
2. Crawl4AI reaches target sites over its egress network, which has no other member. `gw_priority: 1` on that attachment makes it the default gateway of the container.
3. `CRAWL4AI_ALLOW_INTERNAL_URLS` is `false` in every environment template, and no Compose file gives Crawl4AI a proxy variable. What Crawl4AI does with these settings is a fact of the upstream image, and [Deployment](../deployment/README.md) owns it.

The [Compose egress check](compose-egress-check.md) verifies these rules. A Compose file of your own needs the same two networks, the same gateway priority, the same setting and no proxy variable.

## Provider egress

SearXNG joins the egress network because it queries the search engines itself. In the local stacks the orchestrator joins `egress` for DNS resolution and remote model endpoints, while local llama.cpp model servers stay on `internal` only. In the production slice the orchestrator reaches the model services and DNS over the external `app-network`.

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
