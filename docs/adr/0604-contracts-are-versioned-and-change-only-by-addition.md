# Contracts are versioned and change only by addition

The first route, `/search`, had no version, so any change of a field would have broken every agent at once. The routes carry `/v1` in the path and each response names its version in `schema_version`. Within a version a contract only gains optional fields and values, and a breaking change needs a new version. `/search` stays as an alias of `/v1/search`, so that existing callers keep working.

Governs [Agent interface](../specification/agent-interface/README.md), [REST routes](../specification/agent-interface/rest-routes.md#versions), `orchestrator/app.py`, `orchestrator/models.py` and `orchestrator/structured_models.py`.
