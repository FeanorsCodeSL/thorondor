# Run Crawl4AI with the upstream hardening and probe its `/health`

Crawl4AI runs a browser on pages that anyone can publish. Its container copies the posture of the upstream project: a non-root user, a read-only root filesystem, no Linux capabilities, no privilege escalation, a process limit and named writable `tmpfs` paths. Only the value of the process limit differs: 2,048 instead of 512, because Thorondor opens up to twelve pages at once ([0240](0240-a-browser-session-ends-after-25-pages.md)). The health check calls the public `/health` route; the earlier probe of Redis was rejected because Redis is an implementation detail of the image. The release guard requires each of these settings.

Governs [URL safety](../specification/url-safety/README.md), [Compose egress check](../specification/url-safety/compose-egress-check.md), `docker-compose.yml`, `docker-compose.production.yml` and `scripts/check_compose_egress.py`.
