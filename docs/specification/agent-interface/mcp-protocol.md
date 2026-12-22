# MCP protocol
[Agent interface](README.md) · [System specification](../README.md)

This page owns how the endpoint `/mcp` speaks the Model Context Protocol: the revision, the headers, the lifecycle and the protocol errors. The server is the MCP Python SDK, the package [`mcp`](https://pypi.org/project/mcp/) at the version that `orchestrator/requirements.txt` pins. The protocol belongs to the MCP specification, whose revision `2026-07-28` is at `https://modelcontextprotocol.io/specification/2026-07-28`. This page states only what the code and the tests of this repository show.

## Endpoint

- `orchestrator/app.py` mounts the server at `/mcp`. The middleware maps `/mcp` to the mounted path without a redirect, so `/mcp` and `/mcp/` are the same endpoint.
- The server is stateless (`stateless_http=True`): each request stands alone, and a response has no `mcp-session-id` header.
- `server/discover` returns `supportedVersions` with the one value `2026-07-28`.

## Requests of revision `2026-07-28`

A request is one JSON-RPC message in a `POST`.

| Part | Value |
|---|---|
| `params._meta["io.modelcontextprotocol/protocolVersion"]` | `2026-07-28` |
| `params._meta["io.modelcontextprotocol/clientCapabilities"]` | An object |
| `params._meta["io.modelcontextprotocol/clientInfo"]` | Optional: `name` and `version` |
| Header `MCP-Protocol-Version` | The same version as in `_meta` |
| Header `Mcp-Method` | The JSON-RPC method |
| Header `Mcp-Name` | For `tools/call`, the tool name |
| Header `Accept` | `application/json, text/event-stream` |

- The middleware removes spaces and tabs around the value of each header whose name starts with `mcp-`.
- The answer is one JSON body with `resultType` set to `complete`.

## Legacy handshake

An `initialize` request without the headers above is served by the older lifecycle. The test sends protocol version `2025-11-25` and receives `200` as `text/event-stream`.

The two are told apart by the envelope: a request that carries the protocol version in `_meta` but has no `MCP-Protocol-Version` header is refused with `HEADER_MISMATCH`, whatever its method. It is not treated as a legacy request.

## Errors

| HTTP status | JSON-RPC code | Cause |
|---|---|---|
| `400` | `HEADER_MISMATCH` of `mcp_types` | The version header is missing, or `Mcp-Method` differs from the method |
| `400` | `-32022`, with `data.supported` and `data.requested` | The server does not support the version |
| `400` | `-32602` | `_meta` is missing |
| `404` | `-32601`, with the method in `data` | The method is unknown or removed, for example `ping` |

- The error answers with the `id` of the request.
- Two checks answer before the protocol layer and are not JSON-RPC: the body limit is `413` with the REST body ([Errors and status codes](errors-and-status-codes.md)), and a `Host` outside the allowlist is `421` ([Access](access.md)).
- Errors of a tool call are in [MCP tools](mcp-tools.md#limits).

## Other primitives and cache hints

- Thorondor registers tools only. The SDK also answers the prompt and resource methods, with empty lists.
- The server sends no list-change notification. A client reads the lists again when it needs them.
- Every cacheable method answers with `ttlMs` set to `0` and `cacheScope` set to `private`. The hints say nothing about the page cache.

## Decision

- [MCP over HTTP is stateless at one path](../../adr/0609-mcp-over-http-is-stateless-at-one-path.md)
- [A current MCP request without its version header is refused](../../adr/0610-a-current-mcp-request-without-its-version-header-is-refused.md)
- [The legacy MCP handshake is served](../../adr/0614-the-legacy-mcp-handshake-is-served.md)
- [Whitespace around MCP headers is ignored](../../adr/0615-whitespace-around-mcp-headers-is-ignored.md)
- [MCP cache hints are private with no lifetime](../../adr/0616-mcp-cache-hints-are-private-with-no-lifetime.md)
- [Prompts and resources stay empty and lists send no notification](../../adr/0618-prompts-and-resources-stay-empty-and-lists-send-no-notification.md)
- [The MCP Python SDK 2 serves the protocol](../../adr/0624-the-mcp-python-sdk-2-serves-the-protocol.md)
