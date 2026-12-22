# Cache maintenance is a local command

An operator needs to inspect the cache and to delete one URL. Both are a command that works on the database file inside the container. There is no HTTP route for them, because the service has no authentication and the route would be an open administration endpoint.

Governs [Page fetch](../specification/page-fetch/README.md), [Cache maintenance command](../specification/page-fetch/cache-maintenance.md) and `orchestrator/page_cache.py`.
