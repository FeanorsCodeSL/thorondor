# Contracts are versioned and reject unknown request fields

The first route, `/search`, had no version, so any change of a field would have broken callers silently. The routes carry `/v1` in the path, each response names its version in `schema_version`, and `/search` stays as an alias of `/v1/search`. Request models forbid unknown fields (`extra="forbid"`) so retired or unrecognized arguments fail with HTTP `422` instead of being silently ignored; before 1.0, secondary surfaces (crawl jobs, page caching, diffing, target watches, structured extraction and query-planner decomposition) were deleted cleanly in place rather than carried forward as dead stubs or forked into `/v2`.

Governs [Agent interface](../specification/agent-interface/README.md), [REST routes](../specification/agent-interface/rest-routes.md#versions), `orchestrator/app.py` and `orchestrator/models.py`.
