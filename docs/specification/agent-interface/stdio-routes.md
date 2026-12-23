# Stdio routes
[Agent interface](README.md) · [System specification](../README.md)

This page owns the two ways to reach the MCP tools over standard input and output: the command `thorondor-mcp`, and `main()` of `orchestrator/mcp_server.py` inside the orchestrator container. Both run the stdio proxy of `thorondor_cli/mcp_proxy.py`. The running orchestrator does the work of every session, so its slots, caches and limits hold for all agents together. [Configurator](../configurator/README.md) writes the client entry of `thorondor-mcp`.

| | `thorondor-mcp` | In the orchestrator container |
|---|---|---|
| Starts with | The command that `pyproject.toml` installs | `main()` in `orchestrator/mcp_server.py` |
| Runs | On the machine of the agent client | In the orchestrator container, one process per session |
| `http://localhost:8080` is | The port that the default configuration publishes | The service in the same container |
| Reads its variables from | The environment of the agent client | The environment of the container, so it follows the configured limits |

## `thorondor-mcp`

1. The client starts the command.
2. A tool call becomes one `POST` to the route of the same operation at `THORONDOR_BASE_URL`, with `null` arguments left out. The proxy checks no request limit itself.
3. The proxy reuses one shared `httpx.AsyncClient` across all tool calls in the session, passes each route's answer timeout on `client.stream(...)`, reads the response up to its byte limit and returns the body, or translates the error ([Errors and status codes](errors-and-status-codes.md#errors-only-the-stdio-proxy-returns)). The MCP server lifespan closes the shared client with `aclose()` when the stdio process exits.

| Variable | Default | Meaning |
|---|---|---|
| `THORONDOR_BASE_URL` | `http://localhost:8080` | Address of the orchestrator |
| `THORONDOR_API_KEY` | Empty | When set, sent as `Authorization: Bearer <value>`. The orchestrator does not read it; it serves a reverse proxy that authenticates ([Access](access.md)) |
| `MAX_RESPONSE_BODY_BYTES` | `2097152` | Limit for the REST response and for the MCP result. Give it the value of the orchestrator |
| `SEARCH_ROUTE_DEADLINE_S`, `FETCH_ROUTE_DEADLINE_S`, `MAP_ROUTE_DEADLINE_S`, `SITE_CRAWL_ROUTE_DEADLINE_S` | `150`, `60`, `90`, `120` | The route deadlines of the orchestrator, part of the [wait for an answer](#wait-for-an-answer). Give them its values |
| `ADMISSION_WAIT_S` | `30` | The same for the wait for a slot |

The proxy imports `thorondor_contracts.py` and `thorondor_mcp.py`, and nothing from `orchestrator/`. The defaults of the limits live in `thorondor_contracts.py` and `thorondor_cli/mcp_proxy.py` under the standalone client exception of [ADR 0802](../../adr/0802-explicit-environment-keys.md).

## In the orchestrator container

A client that can run Docker needs no installation:

```bash
docker exec -i <container> python -c 'from orchestrator.mcp_server import main; main()'
```

`main()` runs the proxy until standard input closes. It builds no runtime: the session opens no database and calls no service but the orchestrator.

The orchestrator image holds `thorondor_cli/__init__.py` and `thorondor_cli/mcp_proxy.py`, and nothing else of that package. `python -m orchestrator.mcp_server` starts nothing, because the module has no `__main__` block.

## Wait for an answer

The proxy waits for the deadline of the route, plus `ADMISSION_WAIT_S`, plus ten seconds. The orchestrator has answered or refused before that ([Request limits](request-limits.md#flow)), so the proxy never gives up on a request that the orchestrator still accepts. With the defaults it waits 190 seconds for a search, 100 for a fetch, 130 for a map and 160 for a crawl.

A `thorondor-mcp` on another machine does not see the environment of the orchestrator. When the operator raises a deadline or `ADMISSION_WAIT_S`, set the same value in the environment of the client.

## Limits

- A `MAX_RESPONSE_BODY_BYTES` below `1`, or a limit that is not a number, in the environment of the proxy fails the calls that read it with JSON-RPC error `-32603`.
- While the orchestrator is stopped, a call returns `thorondor_unreachable`. The session stays open, and subsequent calls reuse the same HTTP client once the orchestrator runs again.
- Cancelling a proxy call closes its REST request, which stops the work in the orchestrator ([Request limits](request-limits.md#cancellation)).
- The proxy sends no `X-Request-ID`; the orchestrator generates one.

## Decision

- [`thorondor-mcp` is a REST proxy with shared contracts](../../adr/0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md)
- [One process serves every agent](../../adr/0630-one-process-serves-every-agent.md)
