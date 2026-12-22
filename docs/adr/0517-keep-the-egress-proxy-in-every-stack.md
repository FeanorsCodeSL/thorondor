# Keep the egress proxy in every stack

The first-party egress proxy carried the crawler's traffic until Crawl4AI got a route and a proxy of its own. The service, its image and its configuration stay in every Compose file without a client, because existing deployments may depend on them. Removing the proxy in the same change as the new crawler networks was rejected for that reason.

Governs [URL safety](../specification/url-safety/README.md), [Egress proxy](../specification/url-safety/egress-proxy.md), `ssrf-proxy/proxy.py`, `docker-compose.yml` and `docker-compose.production.yml`.
