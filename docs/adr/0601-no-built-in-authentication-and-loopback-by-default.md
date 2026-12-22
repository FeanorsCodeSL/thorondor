# No built-in authentication, and loopback by default

Search, fetch, map, crawl, crawl jobs and MCP accept every caller that reaches the port, and `ORCHESTRATOR_HOST` is `127.0.0.1` in the example configuration. The service has no authentication for the convenience of development, and the operator adds authentication, TLS and rate limits in a reverse proxy. Binding to the local machine keeps the default private, and publishing the port to a network is an explicit choice in the environment file, without a fallback in Compose. When the fetch, map, crawl and job routes were added, the alternative was to build authentication first; they stay internal behind the operator's proxy instead, and a wider exposure needs an approved design for authentication, so that the trust boundary does not grow silently.

Governs [Agent interface](../specification/agent-interface/README.md), [Access](../specification/agent-interface/access.md), `orchestrator/app.py`, `docker-compose.yml` and `.env.example`.
