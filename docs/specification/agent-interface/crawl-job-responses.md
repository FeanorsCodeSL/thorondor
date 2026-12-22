# Crawl-job responses
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields that the `/v1/crawl/jobs` routes return. The routes are in [REST routes](rest-routes.md) and their headers in [Request fields](request-fields.md#crawl-job-headers). [Site crawl](../site-crawl/README.md) owns how a job runs, recovers and expires.

## `CrawlJobCreateResponse`

| Field | Type | Meaning |
|---|---|---|
| `job` | [`CrawlJobStatus`](#crawljobstatus) | The job |
| `replayed` | boolean | `true` when the idempotency key already had this job |
| `synchronous_max_pages` | integer, 1 to 20 | Value of `CRAWL_SYNC_MAX_PAGES`: the page count up to which the operator advises `POST /v1/crawl`. `POST /v1/crawl` does not enforce it |
| `schema_version` | always `thorondor.crawl-job.v1` | Schema version of this object |

## `CrawlJobStatus`

| Field | Type | Meaning |
|---|---|---|
| `job_id` | 32 hexadecimal characters | Identifier of the job |
| `state` | [job state](outcome-codes.md#crawl-job-states) | State of the job |
| `request` | [`CrawlRequest`](request-fields.md#crawlrequest) | The request, with every default filled in |
| `progress` | [`CrawlJobProgress`](#crawljobprogress) | Counters of the job |
| `failure_summaries` | list of up to 16 strings | Failures of all attempts, recovered ones included |
| `created_at` | date and time | Creation time |
| `started_at` | date and time, or `null` | Start time |
| `terminal_at` | date and time, or `null` | Time at which the job ended |
| `retention_deadline` | date and time, or `null` | Time at which the results expire |
| `cancel_requested` | boolean | `true` while a running job is about to stop after a cancellation request |
| `outcome` | [job outcome](outcome-codes.md#crawl-job-outcomes), or `null` | Why the job ended |
| `warnings` | list of up to 32 strings | Warnings of the crawl |
| `schema_version` | always `thorondor.crawl-job.v1` | Schema version of this object |

### `CrawlJobProgress`

| Field | Type | Meaning |
|---|---|---|
| `pages_target` | integer, 1 or more | Pages to request |
| `pages_processed` | integer, 0 or more | Pages done |
| `pages_succeeded` | integer, 0 or more | Pages with content |
| `pages_failed` | integer, 0 or more | Pages without content |
| `results_available` | integer, 0 or more | Results that can be read |
| `attempts` | integer, 0 or more | Attempts started |

## `CrawlJobResultPage`

| Field | Type | Meaning |
|---|---|---|
| `job_id` | 32 hexadecimal characters | Identifier of the job |
| `state` | [job state](outcome-codes.md#crawl-job-states) | State of the job |
| `results` | list of [`FetchResult`](fetch-response.md#fetchresult) | The results after the cursor |
| `next_cursor` | string, or `null` | Cursor for the next request; `null` when there is none to give |
| `complete` | boolean | `true` when the job has ended and every result was read |
| `returned_items` | integer, 0 or more | Results in this page |
| `returned_bytes` | integer, 0 or more | Bytes of those results |
| `schema_version` | always `thorondor.crawl-job-results.v1` | Schema version of this object |

## Reading the results

1. Request the first page without `cursor`.
2. Send `next_cursor` as `cursor` in the next request. A page can be read while the job runs; it is then empty when no new result exists.
3. Stop when `complete` is `true`.

## Limits

- A cursor belongs to one job. A cursor of another job, or one past the last result, is `400` with `invalid_cursor`.
- Times are UTC in ISO 8601 form.
