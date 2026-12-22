# Access
[Agent interface](README.md) · [System specification](../README.md)

This page owns who can call the orchestrator. Thorondor authenticates nobody: every caller that reaches the port can use every REST route and `/mcp`. Where the port is published decides who that is.

- `docker-compose.yml` publishes the orchestrator at `ORCHESTRATOR_HOST` and `ORCHESTRATOR_PORT`, and publishes no other service. `.env.example` sets the host to `127.0.0.1`, so only the same machine reaches it.
- `docker-compose.production.yml` publishes no port. The orchestrator is reachable on the networks it joins ([Deployment](../deployment/README.md)).
- To serve other machines, put a reverse proxy in front of every route, `/mcp` included, that terminates TLS, authenticates, authorizes and limits the rate of each caller. `thorondor-mcp` can send it a bearer token ([Stdio routes](stdio-routes.md)).

## Host and Origin allowlists of `/mcp`

The MCP SDK checks the headers `Host` and `Origin` of a request to `/mcp` against `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`, as protection against DNS rebinding. A `Host` outside the list is `421`.

- `orchestrator/mcp_server.py` reads both variables when it is imported, as comma-separated lists. An absent or blank variable takes the list in the code.
- The lists in the code allow `127.0.0.1`, `localhost`, `[::1]`, `thorondor` and `orchestrator`, each with any port.
- A client that reaches `/mcp` under another name needs that name in `MCP_ALLOWED_HOSTS`.

## What is not identity

The following values pass routing or group data. None of them proves who the caller is:

- the `Host` and `Origin` allowlists;
- the MCP protocol headers and `clientInfo`;
- `X-Thorondor-Job-Scope`, `Idempotency-Key` and `X-Request-ID`.

A reverse proxy that serves several callers replaces `X-Thorondor-Job-Scope` with a value of its own for each authenticated caller, so that one caller cannot name the scope of another.

## Decision

- [No built-in authentication, and loopback by default](../../adr/0601-no-built-in-authentication-and-loopback-by-default.md)
- [`/mcp` accepts only allowed Host and Origin values](../../adr/0613-mcp-accepts-only-allowed-host-and-origin-values.md)
