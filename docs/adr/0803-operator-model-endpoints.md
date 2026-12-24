# Model servers are operator endpoints with optional profiles

Search needs an embedding model and a reranker. The first-party code embeds no model: each one is an HTTP endpoint with a small contract, set by an environment variable, and the local llama.cpp servers in `docker-compose.llamacpp.yml` are an optional Compose profile. The reasons are that an operator can reuse a server that already runs, and that the license of an inference server can change between releases, so the operator chooses a server whose license fits.

Governs [Deployment](../specification/deployment/README.md), [Model servers](../specification/deployment/model-servers.md), [Configuration](../specification/deployment/configuration.md), `docker-compose.yml`, `docker-compose.llamacpp.yml` and `docker-compose.production.yml`.
