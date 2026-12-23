# A generated overlay maps host-local model servers for the orchestrator

The orchestrator calls both the embedding server and the reranker directly and already joins the `egress` network in the base Compose files, so remote BYO model servers need no extra network overlay. Only when mode `byo` rewrites a `localhost` or `127.0.0.1` embedding or reranker endpoint to `host.docker.internal` does the configurator generate `docker-compose.host-endpoints.yml`, adding `extra_hosts: ["host.docker.internal:host-gateway"]` on `orchestrator` so Docker Engine on Linux resolves the host address. Generating a `chunker` overlay or attaching an overlay for remote BYO servers was rejected because no standalone chunker container exists and remote endpoints already route over `egress`.

Governs [Configurator](../specification/configurator/README.md), [Endpoints and host overlay](../specification/configurator/endpoints-and-host-overlay.md) and `thorondor_cli/state.py`.
