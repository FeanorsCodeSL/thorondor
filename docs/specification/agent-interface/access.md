# Access
[Agent interface](README.md) · [System specification](../README.md)

This page owns who can call the orchestrator. Thorondor authenticates nobody: every caller that reaches the port can use every REST route and `/mcp`. Where the port is published decides who that is.

- `docker-compose.yml` publishes the orchestrator at `ORCHESTRATOR_HOST` and `ORCHESTRATOR_PORT`, and publishes no other service. `.env.example` sets the host to `127.0.0.1`, so only the same machine reaches it.
- `docker-compose.production.yml` publishes no port. The orchestrator is reachable on the networks it joins ([Deployment](../deployment/README.md)).
- To serve other machines, put a reverse proxy in front of every route, `/mcp` included, that terminates TLS, authenticates, authorizes and limits the rate of each caller. `thorondor-mcp` can send it a bearer token ([Stdio routes](stdio-routes.md)).

## Host and Origin allowlists of `/mcp`

The MCP SDK checks the headers `Host` and `Origin` of a request to `/mcp` against `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`, as protection against DNS rebinding. A `Host` outside the list is `421` and an `Origin` outside the list is `403`.

- `orchestrator/settings.py` reads both variables as required non-empty comma-separated lists, stripping whitespace around each item, preserving case and scheme/port patterns, and rejecting missing, blank or empty-entry values at startup. Server code holds no fallback list.
- `orchestrator/app.py` constructs the `/mcp` transport with `build_mcp_http_app` in `orchestrator/mcp_server.py` during application lifespan startup from `PipelineDeps.mcp_allowed_hosts` and `PipelineDeps.mcp_allowed_origins`, enters `mcp.session_manager.run()`, and clears the active transport on shutdown. Calling `/mcp` while the lifespan is inactive returns `503` (`mcp_not_ready`).
- The tracked templates allow `127.0.0.1`, `localhost`, `[::1]`, `thorondor` and `orchestrator`, each with any port, and every Compose stack (including `thorondor_cli/assets/docker-compose.yml`) forwards both variables.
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
