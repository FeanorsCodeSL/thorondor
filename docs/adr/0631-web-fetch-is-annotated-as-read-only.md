# `web_fetch` is annotated as read-only

All four MCP tools (`web_search`, `web_fetch`, `web_map` and `web_crawl`) are annotated with `readOnlyHint: true` and `openWorldHint: true`. Known-URL fetches read live pages without writing a local page cache or mutating local state, so marking `web_fetch` as read-only aligns tool safety hints with actual behavior and prevents agent clients from displaying spurious write warnings. Keeping the earlier non-read-only annotation (`readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: false`) was rejected once local page-cache storage was removed from `web_fetch`.

Governs [Agent interface](../specification/agent-interface/README.md), [MCP tools](../specification/agent-interface/mcp-tools.md#descriptors) and `thorondor_mcp.py`.
