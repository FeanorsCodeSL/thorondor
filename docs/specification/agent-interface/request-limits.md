# Request limits
[Agent interface](README.md) · [System specification](../README.md)

This page owns the limits that hold for a whole request: body size, response size, admission, deadlines and cancellation. `ResourcePolicy` in `orchestrator/resource_policy.py` holds the values, which come from environment variables ([Deployment](../deployment/README.md) lists their defaults). The limits of one field are in [Request fields](request-fields.md), and the error of each limit is in [Errors and status codes](errors-and-status-codes.md).

## Flow

1. The middleware compares the declared and then the real body size of every `POST`, `PUT` and `PATCH` with `MAX_REQUEST_BODY_BYTES`, on every path, `/mcp` included. This happens before validation. A `Content-Length` that is not a number is ignored and the real size counts.
2. The request model checks the fields.
3. The operation takes a slot of its route. While all of them are taken, it waits up to `ADMISSION_WAIT_S` for its turn, in the order of arrival. With `0` it does not wait. A request that gets no slot in that time is refused.
4. The route deadline starts when the slot is taken, so the wait does not shorten it. When it expires, the work is cancelled.
5. The slot is released when the operation ends, whatever the reason.
6. The response is measured against `MAX_RESPONSE_BODY_BYTES`. A larger response is refused, not cut.

## Values per route

| Route | Slots | Deadline |
|---|---|---|
| `search` | `MAX_INFLIGHT_SEARCHES` | `SEARCH_ROUTE_DEADLINE_S` |
| `fetch` | `MAX_INFLIGHT_FETCHES` | `FETCH_ROUTE_DEADLINE_S` |
| `map` | `MAX_INFLIGHT_MAPS` | `MAP_ROUTE_DEADLINE_S` |
| `crawl` | `MAX_INFLIGHT_CRAWLS` | `SITE_CRAWL_ROUTE_DEADLINE_S` |

- The slots belong to the process and are shared by REST, `/mcp` and every [stdio session](stdio-routes.md). A full route does not block another route, and `/health` needs no slot.
- The crawl-job routes have their own slots, `CRAWL_JOB_MAX_INFLIGHT_REQUESTS`, wait up to `ADMISSION_WAIT_S` for one, and have no route deadline. A running job takes a slot of `crawl`; a background refresh of the page cache takes a slot of `fetch`.
- Inside a search, the stages have their own deadlines: `DISCOVERY_TIMEOUT_S`, `CRAWL_TIMEOUT_S`, `CHUNK_TIMEOUT_S` and `RERANKER_TIMEOUT_S`. The default `SEARCH_ROUTE_DEADLINE_S` covers their sum, so a late stage does not cost the whole search; [Configuration](../deployment/configuration.md#request-limits) says when to raise it. [Search](../search/README.md) owns what happens when a stage is late.
- A URL waits for a crawl slot until the deadline of its [page batch](../page-fetch/crawl4ai-client.md#limits), not for `ADMISSION_WAIT_S`.

## Cancellation

- Closing a REST connection cancels the operation, or its wait for a slot. The orchestrator checks the connection every 0.05 seconds.
- Cancelling an MCP call, or closing its HTTP request, cancels the operation and releases its slot.
- An expired deadline cancels the pending calls to other services.
- A crawl job does not depend on the connection that created it. The cancel route stops it.

## Validation at startup

Every byte limit, slot count, `ADMISSION_RETRY_AFTER_S`, `MAX_INTERNAL_FANOUT` and `CHUNK_CONCURRENCY` is at least `1`. Every deadline is above `0`, `CRAWL_TIMEOUT_S` is at least `2`, and `ADMISSION_WAIT_S` is at least `0`. `MAX_CONTENT_BYTES` does not exceed `MAX_RESPONSE_BODY_BYTES`. `MAX_INTERNAL_FANOUT` is not below the configured URL, sub-query, crawl, chunk and profile limits. Another value stops the process at startup.

## Limits

- The limits hold per process. One process serves every agent, so they hold for all agents together and do not tell callers apart. A quota per caller belongs to a reverse proxy ([Access](access.md)).

## Decision

- [One resource policy limits every operation](../../adr/0607-one-resource-policy-limits-every-operation.md)
- [Deadlines and disconnects cancel the work](../../adr/0608-deadlines-and-disconnects-cancel-the-work.md)
- [An oversized response is refused, not cut](../../adr/0612-an-oversized-response-is-refused-not-cut.md)
- [One process serves every agent](../../adr/0630-one-process-serves-every-agent.md)
