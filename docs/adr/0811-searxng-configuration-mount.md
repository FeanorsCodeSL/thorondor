# SearXNG reads its configuration from a mounted folder

SearXNG runs as the published image, so its settings come from files that a stack mounts at `/etc/searxng`. The two image-only stacks mount the folder of `THORONDOR_SEARXNG_CONFIG_DIR` read-only, which keeps SearXNG a component that is only configured. The base stack mounts `./searxng` read-write, and no source explains the difference.

Governs [Deployment](../specification/deployment/README.md), [Compose stacks](../specification/deployment/compose-stacks.md), [Production slice](../specification/deployment/production-slice.md), [Search](../specification/search/README.md), `docker-compose.yml`, `docker-compose.production.yml` and `thorondor_cli/assets/docker-compose.yml`.
