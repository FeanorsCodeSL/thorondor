# Degraded modes
[Search](README.md) · [System specification](../README.md)

What a search returns when a dependency fails, slows down or gives nothing usable. Read this page before you change an error path, a stage deadline or a reason code.

A failure is **total** when the call fails, and **partial** when the response is successful and `stats` shows the loss. Of the dependencies, only SearXNG and chunking can fail a call. `SearchDependencyUnavailable` carries the `dependency` and the `reason`; [Agent interface](../agent-interface/README.md) owns its status code and body.

The tests are in `orchestrator/tests/test_pipeline.py` unless a row names another file.

## Discovery

| Failure | Effect | Proving test |
|---|---|---|
| SearXNG answers no request, or its `/config` is unusable, and the [browser backup](browser-backup.md) brings no result or is off | Total: `searxng`, `searxng_unavailable`. No SearXNG source rests for it | `test_discovery_unavailable_raises_dependency_error`; `test_search_fails_when_searxng_is_stopped_and_the_browser_brings_nothing` in `orchestrator/tests/test_browser_backup.py`; `test_unusable_config_fails_the_search_without_a_search_request` and `test_searxng_that_does_not_answer_rests_no_source` in `orchestrator/tests/test_discovery_stage.py` |
| SearXNG answers no request, and the browser backup has results | Partial: `stats.discovery_status` `degraded`; the search continues with those results | `test_browser_answers_at_once_when_searxng_is_stopped` in `orchestrator/tests/test_browser_backup.py` |
| Every request passes `DISCOVERY_TIMEOUT_S` | Total, as above | `test_discovery_stage_timeout_is_attributed_and_cancels_work` |
| Some requests fail or are late | Partial: `stats.discovery_status` `degraded`; the results that arrived stay; the failed entry of `stats.subquery_diagnostics` has `status` `failed` and a `failure_reason` | `test_partial_discovery_step_failure_keeps_results_and_reports_attempts_and_engines`; `test_slow_first_step_ends_in_time_and_keeps_the_finished_results` and `test_failed_second_step_keeps_the_first_results` in `orchestrator/tests/test_discovery_stage.py` |
| One sub-query returns malformed data | Partial, with `failure_reason` `malformed_response` | `test_malformed_subquery_response_is_isolated_from_healthy_sibling` in `orchestrator/tests/test_discovery_stage.py` |
| No source becomes free for one sub-query in time, and another one has results | Partial, with `failure_reason` `search_provider_unavailable` | `test_subquery_that_never_gets_a_source_costs_only_itself` in `orchestrator/tests/test_discovery_stage.py` |
| SearXNG reports failed engines and has results | Partial: `stats.discovery_status` `degraded`; `stats.unresponsive_engines` names at most 32 engines and their reasons | `test_partial_engine_failure_returns_results_as_degraded` |
| A source refuses | Partial, as above, and `stats.resting_engines` names the source and the end of its [rest](discovery-and-engines.md#rests) | `test_refusal_is_reported_and_starts_a_rest` in `orchestrator/tests/test_discovery_stage.py` |
| The browser backup refuses, fails or is too slow, and another source has results | Partial: `stats.discovery_status` `degraded`; `stats.unresponsive_engines` names `duckduckgo-browser` with the [reason](browser-backup.md#failures), or the failed entry of `stats.subquery_diagnostics` has the `failure_reason` `timeout` | `test_browser_that_brings_nothing_leaves_the_results_of_the_steps` and `test_browser_that_never_answers_ends_with_the_stage_and_rests_nobody` in `orchestrator/tests/test_browser_backup.py` |
| Every SearXNG source rests, and the browser backup has results | Partial: `stats.discovery_status` `degraded`, because no source was free for the sub-query | `test_browser_is_asked_at_once_when_every_other_source_rests` in `orchestrator/tests/test_browser_backup.py` |
| A source rests and is not asked | None on `stats.discovery_status`; `stats.resting_engines` names it | `test_resting_source_that_was_not_asked_leaves_the_status_ok` in `orchestrator/tests/test_discovery_stage.py` |
| The answer of a source is [off topic](discovery-and-engines.md#off-topic-answers) | Partial: `stats.discovery_status` `degraded`; its own results are dropped, and `stats.unresponsive_engines` names it with the reason `off_topic` | `test_off_topic_answer_is_dropped_and_reported` in `orchestrator/tests/test_discovery_stage.py` |
| Every source rests, or `/config` lists none of them, and the browser backup brings no result | Empty: `stats.discovery_status` `unavailable`, `stats.reason` `search_provider_unavailable`, and `stats.resting_engines` | `test_search_while_every_source_rests_says_that_no_provider_is_available` and `test_nothing_is_searched_when_config_lists_no_configured_source` in `orchestrator/tests/test_discovery_stage.py`; `test_search_without_any_source_is_empty_and_names_the_resting_ones` in `orchestrator/tests/test_browser_backup.py` |
| Engines or sub-queries fail and nothing is found | Empty: `stats.discovery_status` `unavailable`, `stats.reason` `search_provider_unavailable` | `test_engine_failure_without_results_is_provider_unavailable` |
| Nothing fails and nothing is found | Empty: `stats.discovery_status` `ok`, `stats.reason` `no_results_from_discovery` | `test_no_discovery_returns_reason` |

`failure_reason` is `timeout`, `transport_error`, `upstream_status_error`, `malformed_response`, `unavailable` or `search_provider_unavailable`.

## Page reading

| Failure | Effect | Proving test |
|---|---|---|
| Some pages fail | Partial: the search continues with the others; `stats.urls_crawled_failed` counts them, and `stats.fetch_outcomes` gives the outcome of each URL and whether a retry can help | `test_partial_crawl_and_dedup_counts_are_reported`, `test_search_exposes_bounded_per_url_fetch_outcomes` |
| Every page fails | Empty: `stats.reason` `all_crawls_failed` | `test_all_crawls_failed_reason` |
| Some pages are not finished after `CRAWL_TIMEOUT_S` | Partial: the search continues with the finished pages; the others have the outcome `upstream_timeout` or `capacity_unavailable` | `test_search_answers_from_finished_pages_when_another_page_never_ends` |
| trafilatura fails on a page | Partial: Crawl4AI's Markdown is used; no field shows it | `test_cleaner_falls_back_to_crawl4ai_markdown_when_html_extraction_fails` in `orchestrator/tests/test_markdown_cleaner.py` |

[Page fetch](../page-fetch/README.md) owns the outcome codes and the deadline of this stage.

## Chunking

| Failure | Effect | Proving test |
|---|---|---|
| One page fails or produces malformed chunk results, and another page has chunks | Partial: the page gives no passages; `stats.pages_unchunked` counts it | `test_per_page_failure_skips_only_that_page` in `orchestrator/tests/test_chunking_service.py`; `test_search_keeps_the_page_beside_a_slow_a_refused_and_a_malformed_one` in `orchestrator/tests/test_chunk_stage.py` |
| The stage passes `CHUNK_TIMEOUT_S`, and a page has chunks | Partial: the pages that were split in time stay; `stats.pages_unchunked` counts the others | `test_deadline_keeps_the_pages_that_were_split_in_time` in `orchestrator/tests/test_chunking_service.py`; `test_search_answers_with_the_pages_that_were_split_before_the_deadline` in `orchestrator/tests/test_chunk_stage.py` |
| No page has chunks, and the stage passes `CHUNK_TIMEOUT_S` | Total: `chunker`, `chunker_timeout`, also when other pages failed before | `test_chunk_stage_timeout_is_attributed_and_cancels_work`; `test_search_fails_with_the_reason_when_no_page_was_split` in `orchestrator/tests/test_chunk_stage.py` |
| No page has chunks, and a page failed before the deadline | Total: `chunker`, `chunker_unavailable` | `test_chunker_unavailable_raises_dependency_error`; `test_all_pages_failing_raises_chunker_unavailable` in `orchestrator/tests/test_chunking_service.py` |
| Every page produces no chunks (for example whitespace-only text) | Empty: `stats.reason` `no_chunks_after_dedup`; `stats.pages_unchunked` counts every page | `test_whitespace_only_pages_return_empty_success` in `orchestrator/tests/test_chunking_service.py` |
| A cleaned page has more than 200,000 characters | Partial: its text is [shortened](cleaning-and-deduplication.md#flow) before segmentation; `stats.pages_shortened` counts it | `test_longer_text_is_cut_at_the_last_paragraph_break` in `orchestrator/tests/test_chunking_service.py`; `test_rest_answer_counts_shortened_and_unchunked_pages` in `orchestrator/tests/test_chunk_stage.py` |
| The embedding server is down, returns an error, or takes longer than `EMBEDDING_TIMEOUT_S` for a page | Partial: `stats.embedding_degraded` is `true`, because the chunks were formed without embedding vectors; [Chunking](../chunking/README.md) owns the fallback | `test_partial_crawl_and_dedup_counts_are_reported`; `test_failed_embedding_batch_degrades_only_its_page_and_preserves_exact_spans` and `test_embedding_timeout_degrades_only_timed_out_page` in `orchestrator/tests/test_chunking_service.py` |

## Reranker

| Failure | Effect | Proving test |
|---|---|---|
| Every batch fails, returns invalid scores or times out before any batch finishes | Partial: `stats.reranked` `false`, `stats.chunks_reranked` `0`, `stats.reranker_batches` and `stats.reranker_batches_failed` record the attempted and failed batches; the chunks keep the order the pre-filter gave them, with scores `1`, `1/2`, `1/3` and so on; no relevance floor; each failed batch logs `reranker_batch_failed` | `test_reranker_down_degrades_not_fails`, `test_relevance_floor_is_not_applied_to_reranker_degraded_fallback`, `test_reranker_first_batch_timeout_degrades_to_position_fallback_with_exact_counts`, `test_invalid_score_on_any_item_rejects_entire_batch_and_logs_warning` in `orchestrator/tests/test_reranker_client.py` |
| A custom reranker without `enforces_stage_deadline` passes `RERANKER_STAGE_TIMEOUT_S` | Partial, as above, and `stats.reranker_batches` is `0` | `test_rerank_stage_timeout_uses_position_fallback_and_cancels_work` |
| Some batches fail, return invalid scores or a later batch passes `RERANKER_STAGE_TIMEOUT_S` after at least one batch finishes | Partial: `stats.reranked` `true`, `stats.reranker_batches_failed` above `0`, `stats.reranker_floor_filled` `true`; completed batch scores stay, unlaunched and failed batches get the floor score below the lowest received score, the relevance floor can drop them, and each failed batch logs `reranker_batch_failed` | `test_partial_reranker_batch_failure_reports_stats_and_keeps_results`, `test_reranker_stage_timeout_preserves_completed_batch_scores_through_run_search`, `test_invalid_score_in_second_batch_preserves_first_batch_and_logs_batch_index` in `orchestrator/tests/test_reranker_client.py` |

`stats.reranked` is also `false` when a search ends before this stage.

## Empty responses

| `stats.reason` | No result left after | Proving test |
|---|---|---|
| `search_provider_unavailable` | Discovery, with failed engines or sub-queries, or without a source to ask | `test_engine_failure_without_results_is_provider_unavailable` |
| `no_results_from_discovery` | Discovery, with no failure | `test_no_discovery_returns_reason` |
| `no_urls_after_selection` | The URL-safety check and URL selection | `test_exclude_domains_merge_with_blocklist` |
| `all_crawls_failed` | Page reading | `test_all_crawls_failed_reason` |
| `no_chunks_after_dedup` | Chunking or the pre-filter | No test reaches it |
| `no_chunks_after_rerank` | The reranker or the relevance floor | `test_empty_reranker_result_returns_reason`, `test_relevance_floor_returns_empty_when_all_reranked_chunks_are_below_floor` |
| `no_evidence_after_quality_gate` | The evidence-quality gate | `test_quality_gate_has_a_stage_specific_empty_reason` |
| `no_evidence_after_output_budget` | The evidence byte limits | No test reaches it |

## Limits

- A search repeats no request to a source. Step 2 of [discovery](discovery-and-engines.md#flow) asks other engines when too few URLs were found, and step 3 opens one page in the browser. The caller decides whether to ask again.
- A stage that passes its deadline cancels its pending work. `SEARCH_ROUTE_DEADLINE_S` limits the whole search; passing it fails the call.

## Decision

- [Engine failures are not an empty result](../../adr/0105-engine-failures-are-not-an-empty-result.md)
- [A search continues with the pages it can read](../../adr/0115-a-search-continues-with-the-pages-it-can-read.md)
- [Discovery and chunking failures fail the call, reranking failures do not](../../adr/0122-discovery-and-chunking-fail-the-call-reranking-does-not.md)
- [A page the chunker fails on is skipped](../../adr/0123-a-page-the-chunker-refuses-is-skipped.md)
- [Search does not retry a failed stage](../../adr/0124-search-does-not-retry-a-failed-stage.md)
- [An empty search is a successful response with a reason](../../adr/0131-an-empty-search-is-a-successful-response-with-a-reason.md)
- [A search keeps the pages it split in time](../../adr/0140-a-search-keeps-the-pages-it-split-in-time.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md)
- [Off-topic answers are dropped](../../adr/0143-off-topic-answers-are-dropped.md)
- [Engines are reached through SearXNG, and one of them also through a browser](../../adr/0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md)
