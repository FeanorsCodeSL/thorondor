# Crawl jobs
[Site crawl](README.md) · [System specification](../README.md)

The life of a durable crawl job: its states, idempotency, cancellation, retries, results and expiry. `CrawlJobManager` in `orchestrator/crawl_jobs.py` runs jobs, and `SqliteCrawlJobStore` in `orchestrator/crawl_job_store.py` stores them ([Job storage and recovery](job-storage-and-recovery.md)). The routes, headers and error bodies are in [Agent interface](../agent-interface/README.md).

Jobs run only while `CRAWL_JOBS_ENABLED` is `true`. Otherwise every job route answers that they are disabled, and the database is not opened. No MCP tool, schedule or webhook exists for a job.

## Flow

1. A create request carries a crawl request, a job scope and an idempotency key. It is stored as a `queued` job.
2. One worker takes the oldest `queued` job, sets it `running` and counts one attempt.
3. The worker runs the [bounded crawl](bounded-crawl.md) traversal with the same scope, robots, politeness and safety rules, in one of the `MAX_INFLIGHT_CRAWLS` slots.
4. Each page result or failure is stored as soon as it exists, so a caller reads progress and results while the job runs.
5. The job reaches one terminal state and keeps it until it expires.

## States

| From | To | When |
|---|---|---|
| `queued` | `running` | The worker takes the job |
| `queued` | `cancelled` | A cancellation is requested |
| `running` | `completed` | No page failed, and the crawl outcome is `completed` or `limit_reached` |
| `running` | `partial` | At least one result is stored, and a page failed or the crawl had another outcome |
| `running` | `failed` | No result is stored, and a page failed or the crawl had another outcome. Also when the worker itself fails on the job, or a restart finds no attempt left |
| `running` | `cancelled` | A cancellation was requested before the job finished |
| `running` | `queued` | The process restarts while attempts are left |
| `completed`, `partial`, `failed`, `cancelled` | `expired` | `CRAWL_JOB_RETENTION_S` has passed since the terminal state |
| `expired` | deleted | A further `CRAWL_JOB_EXPIRED_TOMBSTONE_S` has passed |

## Scope and idempotency

- The job scope is a label that separates the jobs of different callers. It does not authenticate anyone: a deployment that needs separation sets it in the proxy that authenticates the caller.
- A job is found only with the scope that created it. With another scope, status, results and cancellation answer as if it did not exist.
- An idempotency key belongs to one scope. The same key with the same request returns the existing job as a replay. The same key with another request is a conflict.
- Two requests are the same when their validated forms are equal, defaults included.
- The claim ends when the job expires. The same key then creates a new job.

## Cancellation

A `queued` job is cancelled at once. For a `running` job the request is stored, and the crawl stops before its next request to the site. A request in progress, and the [politeness](politeness.md) wait before it, first ends. Results stored until then remain readable. Cancelling a job in a terminal state changes nothing.

## Attempts

- An attempt has its own deadline, `CRAWL_JOB_ATTEMPT_DEADLINE_S`, in place of the deadline of a synchronous crawl.
- An attempt that found no free crawl slot or reached its deadline is repeated. An attempt that returned is repeated only when no page succeeded and its outcome is `rate_limited`, `upstream_failure`, `upstream_timeout` or `deadline_cancelled`.
- The wait before the next attempt starts at `CRAWL_JOB_RETRY_BASE_S`, doubles each time and never exceeds 30 seconds.
- `CRAWL_JOB_MAX_ATTEMPTS` counts all attempts, those after a restart included.
- Each attempt starts again from the seed. A page whose result is already stored is not stored again. A page that succeeds after a failure stops counting as failed; its failure summary remains.

## Results

Results are read in pages, in the order in which they were stored. A cursor belongs to one job. The answer has `complete` `true` only when the job is terminal and no result is left. A job does not return the URL records or the counts of a synchronous crawl.

## Limits

- `CRAWL_JOB_MAX_RECORDS` counts every stored job, terminal and expired ones included. At the limit a new job is refused; a replay still works.
- At most `CRAWL_JOB_MAX_INFLIGHT_REQUESTS` job requests are served at the same time. A further one waits up to `ADMISSION_WAIT_S` for its turn.
- `CRAWL_JOB_RESULT_PAGE_MAX_ITEMS` and `CRAWL_JOB_RESULT_PAGE_MAX_BYTES` are the maximum and the default size of a result page. A page result above that byte limit is not stored and becomes the failure `result_too_large`.
- The scope and the idempotency key have at most 128 bytes each, after surrounding spaces are removed.
- A job keeps at most 16 failure summaries of 256 characters.
- A request with the capability `raw_html` is refused unless `CRAWL_JOB_RAW_HTML_ENABLED` is `true`.
- New jobs are refused while the worker is stopped or cannot reach its database. Status, results and cancellation do not depend on the worker.
- Reading a job never moves its retention deadline.

## Decision

- [Crawl jobs are offered over REST only](../../adr/0301-crawl-jobs-are-rest-only.md)
- [No schedules, notifications, webhooks or browser actions](../../adr/0623-no-schedules-notifications-webhooks-or-browser-actions.md)
- [An idempotency key is claimed atomically with a request fingerprint](../../adr/0303-idempotency-keys-are-claimed-atomically.md)
- [Job retention is absolute](../../adr/0304-job-retention-is-absolute.md)
- [The job store caps its records and its concurrent operations](../../adr/0306-job-records-and-operations-are-capped.md)
- [A crawl that returned a successful page is not retried](../../adr/0309-crawls-with-a-successful-page-are-not-retried.md)
- [Job cancellation is cooperative](../../adr/0310-job-cancellation-is-cooperative.md)
