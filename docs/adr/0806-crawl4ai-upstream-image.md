# Crawl4AI is an upstream image called over HTTP

Every page is read through Crawl4AI, whose license is Apache-2.0 with an attribution requirement. The stacks run the published image of the project and call its HTTP API. The repository holds no Crawl4AI source, builds no Crawl4AI image and does not reimplement it, and an adaptation is made through its documented API and environment variables. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Upstream components](../specification/deployment/upstream-components.md), [Compose stacks](../specification/deployment/compose-stacks.md), `docker-compose.yml`, `docker-compose.production.yml` and `orchestrator/clients/crawl4ai_client.py`.
