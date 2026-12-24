# MCP tools
[Agent interface](README.md) · [System specification](../README.md)

This page owns the four MCP tools: their names, arguments, annotations and results. The tools are the same on `/mcp` and on both [stdio routes](stdio-routes.md). Protocol rules are in [MCP protocol](mcp-protocol.md).

| Tool | Same operation as | Arguments | Success body |
|---|---|---|---|
| `web_search` | `POST /v1/search` | [`SearchRequest`](request-fields.md#searchrequest) | [`SearchResponse`](search-response.md#searchresponse) |
| `web_fetch` | `POST /v1/fetch` | [`FetchRequest`](request-fields.md#fetchrequest) | [`FetchResponse`](fetch-response.md#fetchresponse) |
| `web_map` | `POST /v1/map` | [`MapRequest`](request-fields.md#maprequest) | [`MapResponse`](site-responses.md#mapresponse) |
| `web_crawl` | `POST /v1/crawl` | [`CrawlRequest`](request-fields.md#crawlrequest) | [`CrawlResponse`](site-responses.md#crawlresponse) |

`tools/list` returns the tools in this order.

## Descriptors

- Names, descriptions, annotations and argument types are equal in the orchestrator and in the proxy. The descriptions are constants in `thorondor_contracts.py`, and the annotations are in `thorondor_mcp.py`.
- All four tools (`web_search`, `web_fetch`, `web_map` and `web_crawl`) have `readOnlyHint` and `openWorldHint` set to `true`.
- Every tool schema sets `additionalProperties` to `false` via `register_mcp_tool` in `thorondor_mcp.py`, so unknown or retired arguments fail on both transports.
- The tools advertise no output schema.

## Arguments

1. The MCP SDK checks each argument against the declared parameter types, including `topic`, and rejects unknown arguments because `register_mcp_tool` configures `extra="forbid"`. The SDK owns the shape of that error.
2. The tool drops every argument that is `null`, so the default of the request model applies. An omitted argument and a `null` have the same effect, also for a field that REST refuses as `null`, such as `topic`.
3. The tool measures the arguments as compact UTF-8 JSON and compares the size with `MAX_REQUEST_BODY_BYTES`.
4. The tool builds the request model. A value outside a limit, for example `max_urls` set to `999`, is `invalid_request`.

On a stdio route, the proxy does steps 1 and 2, and the orchestrator does steps 3 and 4 with the REST request.

A call to `tools/call` names the tool in `params.name` and holds the arguments in `params.arguments`:

```json
{
  "name": "web_search",
  "arguments": {"query": "EU AI Act enforcement", "search_profile": "research", "token_budget": 4000}
}
```

## Results

- `structuredContent` holds the body: the response model on success, or the flat error of [Errors and status codes](errors-and-status-codes.md).
- `content` holds one text item with the same body as compact UTF-8 JSON without ASCII escaping (`ensure_ascii=False`).
- `isError` is `true` exactly when the body has the key `error`. A page that failed, or a search without evidence, is not an error.
- `_meta["io.modelcontextprotocol/serverInfo"]` holds the name `thorondor` and `THORONDOR_VERSION`.

## Limits

- The complete `CallToolResult`, both copies of the body and the server identity included, is measured as compact UTF-8 JSON (`model_dump_json(by_alias=True, exclude_none=True).encode("utf-8")`) in `thorondor_mcp.py` and must fit in `MAX_RESPONSE_BODY_BYTES`. A result that is too large becomes the error `response_body_too_large`; it is never cut. A body that REST returns can therefore be too large for MCP.
- A limit smaller than the smallest result that carries the server identity fails every call with JSON-RPC error `-32603`, before the tool runs.
- An unknown tool name is JSON-RPC error `-32602` with the name in `data`.
- An error that the tool does not expect is JSON-RPC error `-32603` with the message `Internal error`, without details.

## Adding or changing an argument

1. Change the request model in `orchestrator/models.py`, or in `thorondor_contracts.py` when the proxy needs the type.
2. Change the function signature in `orchestrator/mcp_server.py` and the same one in `thorondor_cli/mcp_proxy.py`. `test_mcp_proxy_signatures_match_orchestrator` in `thorondor_cli/tests/test_mcp_proxy.py` fails when they differ.
3. Update [Request fields](request-fields.md).

## Decision

- [REST and MCP run the same operation](../../adr/0603-rest-and-mcp-run-the-same-operation.md)
- [A failed tool call is a tool error with a flat body](../../adr/0611-a-failed-tool-call-is-a-tool-error-with-a-flat-body.md)
- [An oversized response is refused, not cut](../../adr/0612-an-oversized-response-is-refused-not-cut.md)
- [`web_fetch` is annotated as read-only](../../adr/0631-web-fetch-is-annotated-as-read-only.md)
