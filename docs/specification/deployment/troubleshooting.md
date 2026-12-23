# Troubleshooting
[Deployment](README.md) · [System specification](../README.md)

Symptoms of a stack that does not start or gives degraded answers, with the cause and the fix. Read this page when a deploy script, a health check or a smoke check fails. Run each `docker compose` command with the [options of the stack](compose-stacks.md#commands-without-a-script).

| Symptom | Cause | Fix |
|---|---|---|
| `docker compose` cannot connect to the Docker engine | Docker is not running | Start Docker and run the script again |
| Compose reports `required variable … is missing a value` | An optional key is absent from `.env` | Add the key and leave it blank ([configuration](configuration.md#rules)) |
| A service restarts again and again | The process rejects a variable | Read the name in `docker compose logs <service>` and correct it |
| `Still missing` a GGUF file | `models/` does not hold the file that `.env.llamacpp` names | `thorondor --project-dir . download-models`, or place the file there ([model servers](model-servers.md#llamacpp-servers)) |
| `SHA-256 mismatch` from `download-models` | The file on disk or the download differs from the pinned one | Find out where the file comes from, then remove it and download again; the command never overwrites it |
| The host port is in use | Another program listens on `ORCHESTRATOR_PORT` | Change `ORCHESTRATOR_PORT` in `.env` and restart with the deploy script |
| `Timed out waiting for service health` | The orchestrator waits for an unhealthy service, listens on another port, or comes from an image without `/health` | Read `docker compose ps`; compare the port; check the tag ([images and releases](images-and-releases.md#limits)) |
| `stats.reranked` is `false` | The reranker is not reachable, still loads its model, or rejects the request | Read the logs of the reranker; check `RERANKER_ENDPOINT` and `RERANKER_PATH` ([model servers](model-servers.md)) |
| `stats.embedding_degraded` is `true` | The embedding server is not reachable, refuses the batch, or needs more than `EMBEDDING_TIMEOUT_S` for a page | Verify `EMBEDDING_ENDPOINT` and, for a host-local server, `docker-compose.host-endpoints.yml` ([model servers](model-servers.md#your-own-endpoints)); lower `EMBEDDING_BATCH_SIZE`; for a slow server, raise `EMBEDDING_TIMEOUT_S` and keep it below `CHUNK_TIMEOUT_S` |
| Every target URL in the production slice fails closed as unsafe | The external `THORONDOR_APP_NETWORK` was created with `--internal` or blocks external DNS from `thorondor` | Run `docker network inspect "$THORONDOR_APP_NETWORK" --format '{{.Internal}}'` (must print `false`) and test DNS lookup from inside `thorondor` ([production slice](production-slice.md#flow)) |
| Every page read fails with a connection error, while `crawl4ai` is healthy | `CRAWL4AI_API_KEY` is blank, so Crawl4AI listens only inside its container | Run the deploy script, which generates the key ([secrets](secrets.md)) |
| Pages end with `upstream_timeout` when several are read at once, and each one alone works | The DNS server of the network answers a limited number of lookups per second and drops the others. AdGuard Home does so with its default of 20 for a whole home network | Raise that limit, or exempt the host; the stack [brings no DNS server of its own](../../adr/0816-the-stack-uses-the-name-servers-of-its-host.md) |
| Single pages fail | The site refuses or is slow. In a site map or crawl, its `robots.txt` may also forbid the page | [Page fetch](../page-fetch/README.md) describes the outcome codes |
| No search results | The search engines limit or block the address of the host, or rest after a refusal | Read `stats.unresponsive_engines` and `stats.resting_engines` of the answer; [degraded modes](../search/degraded-modes.md#discovery) describes the reasons |
