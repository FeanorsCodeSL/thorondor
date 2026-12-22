# The SearXNG limiter passes the container address range

SearXNG has its own limiter, configured by `searxng/limiter.toml`. The file trusts proxies in the loopback ranges and in `172.16.0.0/12`, a private range that Docker uses for its networks, and lets clients from `127.0.0.0/8` and `172.16.0.0/12` pass. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `searxng/limiter.toml` and `thorondor_cli/assets/searxng/limiter.toml`.
