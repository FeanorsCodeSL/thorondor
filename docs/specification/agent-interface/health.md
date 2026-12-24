# Health
[Agent interface](README.md) · [System specification](../README.md)

This page owns the rule for `GET /health` on the orchestrator: it reports only that its own process answers.

- The orchestrator returns `200` with `{"status":"ok"}`.
- The handler reads no settings and calls no other service. It takes no slot, so it answers while every route is full.
- `/health` is the only health route. `/livez` and `/healthz` are `404`.
- The container health check of `orchestrator/Dockerfile` requests `/health` every 30 seconds.

## How a failed dependency shows

A healthy process can have a dependency that does not work. A real request reports it:

- A search returns `503` with `dependency` when discovery or chunking fails ([Errors and status codes](errors-and-status-codes.md)).
- A search returns `200` with `stats.reranked` or `stats.discovery_status` changed when it can continue ([Search response](search-response.md#searchstats)).
- A fetch, map or crawl returns an [outcome code](outcome-codes.md).

A check that must prove the whole chain runs a search. The smoke scripts do that ([Deployment](../deployment/README.md)).

## Limits

- Do not add a call to another service, or a readiness route that makes one.

## Decision

[`/health` reports only its own process](../../adr/0600-health-reports-only-its-own-process.md)
