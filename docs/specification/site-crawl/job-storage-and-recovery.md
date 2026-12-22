# Job storage and recovery
[Site crawl](README.md) · [System specification](../README.md)

How [crawl jobs](crawl-jobs.md) are stored, why one process owns the database, and what happens at a restart or a storage failure. `SqliteCrawlJobStore` in `orchestrator/crawl_job_store.py` owns the file named by `CRAWL_JOB_PATH`; the volume that holds it is in [Deployment](../deployment/README.md).

## One process per database

The start of a runtime returns every `running` job to the queue, because it takes those jobs for interrupted ones. It does not check whether another process still runs them. Two processes on one file would therefore run the same job twice. The runtime does not detect the second process, so the deployment keeps the rule:

- one orchestrator replica;
- one Uvicorn worker, as the command of `orchestrator/Dockerfile` starts it;
- no other runtime on the same file. A [stdio session](../agent-interface/stdio-routes.md) in the orchestrator container is none: it only calls the running service.

Inside the process, one worker task runs one job at a time.

## Stored data

The database holds the crawl request with its URL, the page results, the failure summaries, the counters and the times of each job. The job scope and the idempotency key are stored only as SHA-256 hashes. At expiry the results are deleted and the idempotency claim is released; the request, the counters and the failure summaries remain until the expired record is deleted. Setting `CRAWL_JOBS_ENABLED` to `false` leaves the file as it is.

Expired data is removed when a job is created, read, cancelled or taken by the worker, and by the idle worker once a minute.

## Recovery at start

1. The database is opened and its integrity and schema are checked.
2. Each `running` job is settled:
   - with a stored cancellation, it becomes `cancelled`;
   - with no attempt left, it becomes `failed` with the summary `restart_retry_exhausted`;
   - otherwise it becomes `queued`.
3. The worker starts. A recovered job crawls again from its seed. The results already stored remain, and the same page is not stored twice.

A shutdown stops the worker without changing the job, so the next start recovers it.

## Storage failures

- A file that is corrupt, is not a database or lacks an expected column is renamed to `<path>.corrupt-<UTC time>`, with its `-wal` and `-shm` files, and a new database is created. The jobs of the renamed file are not recovered, and nothing deletes it.
- A database whose schema version is newer than `JOB_SCHEMA_VERSION` stops the start of the orchestrator and is not changed.
- When the worker cannot read its database, it retries until it can. Until then no job is created.

## Verification

`bash scripts/test-crawl-jobs-compose.sh` proves recovery in containers, without a network. It stops the process after the first stored result, starts it again on the same volume and expects a `completed` job after two attempts, with two different results. It then checks cancellation, expiry and deletion. The script uses its own Compose project, `thorondor-crawl-jobs-test`, and deletes the volume of that project.

## Decision

- [Crawl jobs use SQLite with one process, one worker and one replica](../../adr/0300-crawl-jobs-use-sqlite-in-one-process.md)
- [Crawl jobs and their raw HTML are stored only when the operator opts in](../../adr/0305-job-persistence-is-opt-in.md)
- [An interrupted job restarts from its seed](../../adr/0308-interrupted-jobs-restart-from-the-seed.md)
- [A corrupt job database is set aside and a newer one stops the start](../../adr/0311-corrupt-job-databases-are-set-aside.md)
