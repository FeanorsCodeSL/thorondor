# Stdio routes
[Agent interface](README.md) · [System specification](../README.md)

This page owns the two ways to reach the MCP tools over standard input and output: the command `thorondor-mcp`, and the in-process server of `orchestrator/mcp_server.py`. An agent client uses `thorondor-mcp`; [Configurator](../configurator/README.md) writes its entry.

| | `thorondor-mcp` | In-process server |
|---|---|---|
| Source | `thorondor_cli/mcp_proxy.py` | `main()` in `orchestrator/mcp_server.py` |
| Runs | On the machine of the agent client | In the orchestrator container |
| Work is done by | The running orchestrator, over REST | Its own process, with its own runtime |
| Needs | A reachable orchestrator | The orchestrator's environment and services |

## `thorondor-mcp`

1. The client starts the command that `pyproject.toml` installs.
2. A tool call becomes one `POST` to the route of the same operation at `THORONDOR_BASE_URL`, with `null` arguments left out. The proxy checks no request limit itself.
3. The proxy reads the response up to its byte limit and returns the body, or translates the error ([Errors and status codes](errors-and-status-codes.md#errors-only-the-stdio-proxy-returns)).

| Variable | Default | Meaning |
|---|---|---|
| `THORONDOR_BASE_URL` | `http://localhost:8080` | Address of the orchestrator |
| `THORONDOR_API_KEY` | Empty | When set, sent as `Authorization: Bearer <value>`. The orchestrator does not read it; it serves a reverse proxy that authenticates ([Access](access.md)) |
| `MAX_RESPONSE_BODY_BYTES` | `2097152` | Limit for the REST response and for the MCP result. Give it the value of the orchestrator |

The proxy imports `thorondor_contracts.py` and `thorondor_mcp.py`, and nothing from `orchestrator/`.

## In-process server

Run it in the orchestrator container:

```bash
docker exec -i <container> python -c 'from orchestrator.mcp_server import main; main()'
```

1. `main()` builds the runtime from the environment and starts it: the page cache and, when jobs are enabled, the crawl-job store and its worker.
2. It serves the four tools until standard input closes, then closes the runtime.

It is supported only with `CRAWL_JOBS_ENABLED=false`. With jobs enabled it is a second process on the job database, and [Site crawl](../site-crawl/README.md) owns the rule of one process per job database. `python -m orchestrator.mcp_server` starts nothing, because the module has no `__main__` block.

## Limits

- The timeouts of the proxy are the default route deadlines in `thorondor_contracts.py`: 120 seconds for search and crawl, 90 for map and 60 for fetch. They do not follow the deadlines that the orchestrator is configured with.
- A `MAX_RESPONSE_BODY_BYTES` below `1` in the proxy's environment fails every call with JSON-RPC error `-32603`.
- Cancelling a proxy call closes its REST request, which stops the work in the orchestrator ([Request limits](request-limits.md#cancellation)).
- The proxy sends no `X-Request-ID`; the orchestrator generates one.
- The in-process server has its own admission slots, separate from those of the running orchestrator.

## Decision

- [`thorondor-mcp` is a REST proxy with shared contracts](../../adr/0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md)
- [An in-process stdio server exists beside the proxy](../../adr/0619-an-in-process-stdio-server-exists-beside-the-proxy.md)
