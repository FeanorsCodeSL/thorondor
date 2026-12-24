# Intersect the caller's domains with the operator's allowlist

A search request can name the domains it wants, but a locked-down deployment must limit the crawler whatever the request says; with request fields alone the operator would have to trust every caller. `ALLOWLIST_ONLY=true` makes `DOMAIN_ALLOWLIST` binding for every operation, and a search uses the intersection of that list and its `domains`, so that a caller can only narrow the operator's list.

Governs [URL safety](../specification/url-safety/README.md), [Domain lists](../specification/url-safety/domain-lists.md), `orchestrator/pipeline.py` and `orchestrator/pipeline_seams.py`.
