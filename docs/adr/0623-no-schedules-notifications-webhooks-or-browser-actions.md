# No schedules, notifications, webhooks or browser actions

Thorondor acts only when it is called, and the agent runtime that calls it owns schedules, notifications and every follow-up. A scheduler, a queue or a browser-action surface is not added only because a project it was compared with has one; browser actions need a design of their own with their own threat model, and a webhook would need the same egress protection as a crawl and bounded retries.

Governs [Agent interface](../specification/agent-interface/README.md), [REST routes](../specification/agent-interface/rest-routes.md#limits) and `orchestrator/app.py`.
