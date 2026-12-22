# The pipeline alone resolves request limits

REST and MCP offer the same search. When each filled in missing limits itself, MCP ignored the operator's settings and the same query gave two answers. Both therefore pass the request on as it came, and `_request_limits` alone applies the request, the profile and the default, in that order.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md) and `orchestrator/pipeline.py`.
