# Give the crawler a control network and an egress network of its own

Crawl4AI needs a route to target sites, and its API must stay reachable for the orchestrator alone. It joins an internal control network that it shares only with the orchestrator, and an egress network that no other service joins, and it publishes no port. The general `internal` network, where the crawler was before, gave it neither an outbound route nor an isolated API. The release guard checks that the rendered Compose files keep this isolation.

Governs [URL safety](../specification/url-safety/README.md), [Networks](../specification/url-safety/networks.md), [Compose egress check](../specification/url-safety/compose-egress-check.md), `docker-compose.yml`, `docker-compose.production.yml` and `scripts/check_compose_egress.py`.
