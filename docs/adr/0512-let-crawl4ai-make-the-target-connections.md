# Let Crawl4AI's own proxy make the target connections

Crawl4AI 0.9.2 starts a proxy inside its container that pins the address of each target. While the container had no route to the Internet except the first-party egress proxy, that inner proxy could not work, and every selected public page failed before extraction. Crawl4AI therefore has a route of its own, `CRAWL4AI_ALLOW_INTERNAL_URLS` stays `false`, and no variable points the container at another proxy, so that the upstream proxy stays the authority for every browser connection. Keeping an older image behind the first-party proxy was the interim arrangement that this choice replaced.

Governs [URL safety](../specification/url-safety/README.md), [Networks](../specification/url-safety/networks.md), [Egress proxy](../specification/url-safety/egress-proxy.md), `docker-compose.yml` and `docker-compose.production.yml`.
