# Every environment key is explicit

The stacks read more than one hundred environment variables. Each one is a key of a tracked template, the Compose files use no fallback value, and the orchestrator, the chunking service and the egress proxy refuse to start when a required key is missing. An optional key stays present and blank. The release guard rejects a fallback in a Compose file or template. `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` are the exception: the code holds the same default as the template. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Configuration](../specification/deployment/configuration.md), `.env.example`, `.env.llamacpp.example`, `.env.production.example`, `orchestrator/settings.py`, `semantic-chunking-service/chunking/settings.py`, `ssrf-proxy/proxy.py` and the Compose files.
