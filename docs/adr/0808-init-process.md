# The orchestrator and the chunking service run under an init process

The orchestrator and the chunking service run `uvicorn` as the start command of their container. Both services set `init: true`, so Docker runs an init process as PID 1, which collects ended child processes. The reason, zombie processes, is given only by the subject of commit `a2df0d5`.

Governs [Deployment](../specification/deployment/README.md), [Compose stacks](../specification/deployment/compose-stacks.md), `docker-compose.yml` and `docker-compose.production.yml`.
