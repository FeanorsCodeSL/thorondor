# Run Crawl4AI with the upstream hardening and probe its `/health`

Crawl4AI runs a browser on pages that anyone can publish. Its container copies the posture of the upstream project: a non-root user, a read-only root filesystem, no Linux capabilities, no privilege escalation, a process limit and named writable `tmpfs` paths. The health check calls the public `/health` route; the earlier probe of Redis was rejected because Redis is an implementation detail of the image. The release guard requires each of these settings.

Governs [URL safety](../specification/url-safety/README.md), [Compose egress check](../specification/url-safety/compose-egress-check.md), `docker-compose.yml`, `docker-compose.production.yml` and `scripts/check_compose_egress.py`.
