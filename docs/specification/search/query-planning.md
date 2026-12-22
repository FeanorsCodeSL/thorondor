# Query planning
[Search](README.md) · [System specification](../README.md)

How one query becomes the sub-queries that discovery sends to SearXNG. Read this page before you change a planner or a sub-query limit.

A **planner** implements `QueryPlanner` of `orchestrator/interfaces.py`: `plan(query)` returns a list of strings. `build_deps_from_settings` in `orchestrator/pipeline_seams.py` chooses one at startup:

| Condition | Planner | Result |
|---|---|---|
| `LLM_ENDPOINT` and `LLM_MODEL` both have a value | `LlmPlanner` | The sub-queries a chat model proposes |
| Either one is blank | `IdentityPlanner` | The query itself |

Both classes are in `orchestrator/clients/planner.py`. The [Deployment](../deployment/README.md) capability owns the variables.

## Flow

1. `_planned_subqueries` calls the planner when the request has `decompose` `true`. With `decompose` `false` the only sub-query is the query.
2. `LlmPlanner` posts the query to `{LLM_ENDPOINT}/v1/chat/completions` with a system message that asks for one to three sub-queries as a JSON array of strings. It sends `LLM_API_KEY` as a bearer token when the variable has a value.
3. It reads the message content as JSON, drops blank items and keeps the first three (`MAX_PLANNED_SUBQUERIES`).
4. `_planned_subqueries` keeps at most `MAX_SUBQUERIES` items and never more than `MAX_INTERNAL_FANOUT`, and cuts each one to 500 characters.
5. `stats.sub_queries` lists the result, and [discovery](discovery-and-engines.md#flow) asks its free sources for each entry in one SearXNG request.

## Fallback

The search continues with the query as its only sub-query when the planner:

- answers with a status other than `200`, or the request fails;
- returns text that is not a JSON array, a Markdown code fence around the array included, or an array with no usable item;
- takes longer than `DISCOVERY_TIMEOUT_S`.

No field of the response marks this fallback; `stats.sub_queries` holds one entry, the query.

## Limits

- The model receives the query and the system message. It receives no page text.
- `LlmPlanner` returns at most three sub-queries, so a `MAX_SUBQUERIES` above `3` adds none. A value below `3` lowers the limit.
- Sub-queries only find URLs. URL selection, the pre-filter and the reranker use the original query.

## Decision

- [The query planner is optional and passes the query through by default](../../adr/0108-the-query-planner-is-optional.md)
- [A planner contributes at most three sub-queries](../../adr/0109-a-planner-contributes-at-most-three-sub-queries.md)
