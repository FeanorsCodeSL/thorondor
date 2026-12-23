# Compose egress check
[URL safety](README.md) · [System specification](../README.md)

What `scripts/check_compose_egress.py` requires of a Compose configuration. This page owns the rules for the crawler's networks and container, and the places where the check runs. Read it before you change the `crawl4ai` service or the script.

## Flow

1. `docker compose ... config --format json` renders a configuration.
2. The script reads that JSON from standard input. `--crawl-service` and `--control-peer-service` name the crawler and the one service that may share its control network. `--provider-service` can be repeated.
3. The script prints each broken rule on standard error and exits with `1`, or exits with `0`.

## Rules

| Subject | Rule |
|---|---|
| Control network | The crawler joins exactly one network with `internal: true`, and its only other member is the control peer |
| Egress network | The crawler joins exactly one other network, which this Compose project manages and no other service joins |
| Default gateway | The `gw_priority` of the egress network is higher than that of the control network |
| Environment | `CRAWL4AI_ALLOW_INTERNAL_URLS` is `false`, `CRAWL4AI_API_TOKEN` is defined, and none of `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`, in upper or lower case, and `CRAWL4AI_UPSTREAM_PROXY` is defined |
| Ports and image | The crawler publishes no port, and its image is pinned by digest |
| Container | User `appuser`, a read-only root filesystem, all capabilities dropped, `no-new-privileges:true`, `pids_limit` `2048`, a `mem_limit` above `0`, and the six writable `tmpfs` paths of `REQUIRED_TMPFS_TARGETS` |
| Crawler health check | Exactly `curl -f http://localhost:11235/health` |
| SearXNG health check | Exactly the local request to `/healthz` in `EXPECTED_SEARXNG_HEALTHCHECK` |
| Control peer | It joins at least one network not declared `internal: true` in Compose so URL safety DNS resolution has an outbound route |
| Provider service | It joins at least one network without `internal: true` |

## Where it runs

`scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1` run the check on four configurations, with `searxng` as the provider service:

| Configuration | Control peer |
|---|---|
| `thorondor_cli/assets/docker-compose.yml` | `orchestrator` |
| `docker-compose.yml` with `docker-compose.llamacpp.yml` (`--profile llamacpp-models`) | `orchestrator` |
| `docker-compose.production.yml` | `thorondor` |
| `docker-compose.yml` with the generated `docker-compose.host-endpoints.yml` | `orchestrator` |

## Limits

- For `docker-compose.production.yml`, Compose YAML cannot inspect whether an external `app-network` was created with `--internal` on the Docker host. Run the live host check in [Networks](networks.md#production-slice) before accepting a production deployment.
- The check proves what a Compose file declares. The [full stack check](../../agents/verify.md#full-stack) covers the running containers.

## Decision

- [Give the crawler a control network and an egress network of its own](../../adr/0513-give-the-crawler-two-networks-of-its-own.md)
- [Set the gateway priority on the crawler's egress network](../../adr/0514-set-the-gateway-priority-on-the-crawler-egress-network.md)
- [Run Crawl4AI with the upstream hardening and probe its `/health`](../../adr/0518-run-crawl4ai-with-the-upstream-hardening.md)
