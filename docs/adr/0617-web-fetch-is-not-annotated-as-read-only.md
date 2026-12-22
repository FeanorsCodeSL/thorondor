# `web_fetch` is not annotated as read-only

`web_search`, `web_map` and `web_crawl` are annotated as read-only, and `web_fetch` is annotated as neither read-only, destructive nor idempotent. Only `web_fetch` can write the page cache. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP tools](../specification/agent-interface/mcp-tools.md#descriptors) and `thorondor_mcp.py`.
