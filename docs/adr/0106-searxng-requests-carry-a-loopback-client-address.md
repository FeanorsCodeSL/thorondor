# SearXNG requests carry a loopback client address

SearXNG's bot detection logs an error for a request that names no client address, which is why a health probe carried the header. The client sends the constant `X-Real-IP: 127.0.0.1` with every search. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md) and `orchestrator/clients/searxng_client.py`.
