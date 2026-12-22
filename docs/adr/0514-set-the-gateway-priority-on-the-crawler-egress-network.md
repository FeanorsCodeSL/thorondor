# Set the gateway priority on the crawler's egress network

A container on two networks has one default gateway, and attaching Crawl4AI to both left the choice implicit, as a separate review found. `gw_priority: 1` on the egress network makes that network the gateway in every Compose file that runs the crawler, and the release guard fails when the priority is missing.

Governs [URL safety](../specification/url-safety/README.md), [Networks](../specification/url-safety/networks.md), [Compose egress check](../specification/url-safety/compose-egress-check.md), `docker-compose.yml`, `docker-compose.production.yml` and `scripts/check_compose_egress.py`.
