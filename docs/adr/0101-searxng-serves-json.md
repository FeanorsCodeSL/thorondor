# SearXNG serves its results as JSON

The orchestrator reads search results with a program, and SearXNG disables every format except HTML by default. `searxng/settings.yml` therefore lists `json` beside `html` under `search.formats`, and the client always asks for `format=json`.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `searxng/settings.yml` and `orchestrator/clients/searxng_client.py`.
