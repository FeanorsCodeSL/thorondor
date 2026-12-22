# Outcome codes
[Agent interface](README.md) · [System specification](../README.md)

This page owns the closed lists of codes that say how an operation ended. A code is a lowercase English identifier, and a caller decides on the code, never on a message. The response models in `orchestrator/models.py` declare each list as a `Literal`, so a value outside the list cannot be returned. `orchestrator/outcome_codes.py` holds the enums that the pipelines use.

## Fetch outcome codes

One per page, in [`FetchResult`](fetch-response.md#fetchresult), [`FetchDiagnostic`](search-response.md#fetchdiagnostic) and the outcome counts. [Page fetch](../page-fetch/README.md) owns when each one arises.

| Code | `retryable` |
|---|---|
| `content` | `false` |
| `empty_shell` | `false` |
| `challenge` | `false` |
| `robots_refused` | `false` |
| `upstream_timeout` | `true` |
| `deadline_cancelled` | `true` |
| `unsafe_redirect` | `false` |
| `unsupported_content` | `false` |
| `unsupported_capability` | `false` |
| `content_too_large` | `false` |
| `extraction_empty` | `false` |
| `malformed_upstream_response` | `false` |
| `upstream_failure` | `true` |
| `rate_limited` | `true` |
| `capacity_unavailable` | `true` |
| `unsafe_target` | `false` |
| `local_processing_failure` | `false` |

A result with `content` is the only one that carries page text.

## Site outcomes

One per map or crawl, in `outcome`. [Site crawl](../site-crawl/README.md) owns when each one arises.

- `completed`
- `partial`
- `cancelled`
- `unsafe_seed`
- `unsafe_redirect`
- `robots_refused`
- `limit_reached`
- `upstream_timeout`
- `deadline_cancelled`
- `malformed_upstream_response`
- `upstream_failure`
- `rate_limited`
- `unsafe_target`
- `local_processing_failure`
- `no_admitted_urls`

## Search reasons

In `stats.reason`: the stage that left no evidence. [Search](../search/README.md) owns when each one arises.

- `search_provider_unavailable`
- `no_results_from_discovery`
- `no_urls_after_selection`
- `all_crawls_failed`
- `no_chunks_after_dedup`
- `no_chunks_after_rerank`
- `no_evidence_after_quality_gate`
- `no_evidence_after_output_budget`

## Crawl-job states

- `queued`
- `running`
- `completed`
- `partial`
- `failed`
- `cancelled`
- `expired`

A job in `queued` or `running` still changes. The other states are final, except that a finished job becomes `expired` when its results are deleted.

## Crawl-job outcomes

In `outcome` of [`CrawlJobStatus`](crawl-job-responses.md#crawljobstatus); `null` until the job ends. The list holds every [site outcome](#site-outcomes) and two more: `failed` and `capacity_unavailable`.

## Adding a code

1. Add the value to the `Literal` in `orchestrator/models.py`, and to the enum in `orchestrator/outcome_codes.py` when a pipeline sets it.
2. Update the expected list in `orchestrator/tests/test_outcome_codes.py`.
3. Decide whether a fetch code belongs in `RETRYABLE_FETCH_OUTCOMES`, which exists in `orchestrator/pipeline.py` and in `orchestrator/fetch_pipeline.py`.

## Decision

- [Outcomes are closed codes](../../adr/0605-outcomes-are-closed-codes.md)
