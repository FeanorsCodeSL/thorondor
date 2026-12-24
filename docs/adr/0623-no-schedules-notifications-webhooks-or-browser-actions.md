# No schedules, notifications, webhooks or browser actions

Thorondor acts only when it is called, and the agent runtime that calls it owns schedules, notifications and every follow-up. Background crawl jobs, local page caching, diffing, target watches, webhooks and browser actions are kept out of scope so Thorondor stays focused on live web search, known-URL fetch, site map and bounded site crawl. A scheduler, a durable job queue, a webhook sender or a browser-action surface is rejected because each requires separate persistence, retry and threat-model boundaries that belong in the calling runtime.

Governs [Agent interface](../specification/agent-interface/README.md), [REST routes](../specification/agent-interface/rest-routes.md#limits), [Page fetch](../specification/page-fetch/README.md), [Site crawl](../specification/site-crawl/README.md), `orchestrator/app.py`, `orchestrator/fetch_pipeline.py` and `orchestrator/site_pipeline.py`.
