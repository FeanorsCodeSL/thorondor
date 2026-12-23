# Search
[System specification](../README.md)

How a query becomes ranked, cited passages from the live web. Read this page before you change discovery, selection, cleaning, reranking or response assembly. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- The path from a query to ranked passages with citations: `run_search` in `orchestrator/pipeline.py` and the stages it calls.
- The configuration of SearXNG in `searxng/`: its engines and its result format.
- The schedule that spaces the requests to each source of search results, and its state.
- [Evidence identity](evidence-identity.md): what `document_id`, `evidence_id` and the offsets of a passage mean across cleaning, chunking and response assembly.
- The effect of each failed dependency on a search.

It does not own how a page is fetched ([Page fetch](../page-fetch/README.md)), how text is split ([Chunking](../chunking/README.md)), which addresses are allowed ([URL safety](../url-safety/README.md)), or the fields, status codes and error bodies of the entry points ([Agent interface](../agent-interface/README.md)).

## How it behaves

1. [Discovery](discovery-and-engines.md) asks a few free sources for the query through SearXNG, by name and with a pause between two requests to one source. A source that refuses rests. When these sources bring too few URLs, the [browser backup](browser-backup.md) opens the result page of DuckDuckGo once. Off-topic answers are dropped, and the other results are merged by URL.
2. [URL selection](url-selection.md) drops unsafe and excluded URLs and keeps at most `max_urls`, spread over engines and domains.
3. Crawl4AI fetches the selected pages. A failed page is left out.
4. [Cleaning](cleaning-and-deduplication.md) turns each page into the Markdown that is cited, drops equal pages, and passes the others to in-process [Chunking](../chunking/README.md).
5. [Passage selection](passage-selection-and-reranking.md) sends at most 50 chunks to the reranker and drops those at or under the relevance floor.
6. [Response assembly](response-assembly.md) fills the token budget with the best chunks and attaches the citations and their [metadata](citation-metadata.md).

Three rules hold throughout:

- A search returns [evidence, not prose](response-assembly.md), and it [keeps no page and no query](response-assembly.md#what-is-kept).
- A passage marked verbatim is an [exact slice](evidence-identity.md) of the cleaned Markdown.
- A failure shows in the response or fails the call by the rules of [Degraded modes](degraded-modes.md).

## Where to change it

| Change | Start in |
|---|---|
| The order of the stages, a stage deadline or a statistic | `orchestrator/pipeline.py` |
| The search engines or the result format | `searxng/settings.yml`, and the same change in `thorondor_cli/assets/searxng/settings.yml`; `DISCOVERY_OPEN_SOURCES` and `DISCOVERY_ENGINES` name the engines that are asked |
| The group, pause, allowance or rest of a source | `orchestrator/source_schedule.py` |
| The steps of discovery, when it has enough URLs, or the off-topic rule | `orchestrator/discovery_stage.py` |
| What is read from SearXNG | `orchestrator/clients/searxng_client.py` |
| The result page that the browser opens, and what is read from it | `orchestrator/clients/browser_discovery.py` |
| When two URLs are the same, or which copy wins | `orchestrator/normalize.py`, `orchestrator/merge.py` |
| Which URLs are read | `orchestrator/selection.py` |
| Unicode/CJK lexical terms and token spans | `orchestrator/text_tokens.py` |
| The text that is cited | `orchestrator/markdown_cleaner.py`, `orchestrator/page_html.py` |
| When two pages are the same | `orchestrator/content_dedup.py` |
| Citation metadata | `orchestrator/evidence_metadata.py` |
| How pages are handed to in-process chunking and verified for exact spans | `orchestrator/chunking/service.py` |
| Which chunks reach the reranker | `orchestrator/prefilter.py` |
| The reranker's request or answer | `orchestrator/clients/reranker_client.py` |
| The rules against boilerplate | `orchestrator/evidence_quality.py` |
| The token budget and the citations | `orchestrator/assembly.py` |
| A default or a limit an operator sets | [Deployment](../deployment/README.md) |

## Source and verification

The tests are in `orchestrator/tests/`. They replace every service with a fake from `orchestrator/fakes.py` or a mock transport, so they need no network.

| Behavior | Implementation | Tests |
|---|---|---|
| [Discovery and engines](discovery-and-engines.md) | `orchestrator/discovery_stage.py`, `orchestrator/source_schedule.py`, `orchestrator/clients/searxng_client.py`, `orchestrator/merge.py`, `orchestrator/normalize.py`, `searxng/` | `test_discovery_stage.py`, `test_source_schedule.py`, `test_discovery_configuration.py`, `test_searxng_client.py`, `test_merge.py`, `test_upstream_contracts.py` |
| [Browser backup](browser-backup.md) | `orchestrator/clients/browser_discovery.py`, `orchestrator/discovery_stage.py`, `orchestrator/source_schedule.py` | `test_browser_discovery.py`, `test_browser_backup.py`, `test_discovery_configuration.py` |
| [URL selection](url-selection.md) | `orchestrator/selection.py`, `orchestrator/text_tokens.py` | `test_selection.py`, `test_text_tokens.py`, `test_pipeline.py` |
| [Cleaning and deduplication](cleaning-and-deduplication.md) | `orchestrator/markdown_cleaner.py`, `orchestrator/page_html.py`, `orchestrator/content_dedup.py` | `test_page_text.py`, `test_markdown_cleaner.py`, `test_content_dedup.py` |
| [Citation metadata](citation-metadata.md) | `orchestrator/evidence_metadata.py` | `test_evidence_metadata.py` |
| [Passage selection and reranking](passage-selection-and-reranking.md) | `orchestrator/prefilter.py`, `orchestrator/text_tokens.py`, `orchestrator/clients/reranker_client.py`, `orchestrator/evidence_quality.py` | `test_prefilter.py`, `test_text_tokens.py`, `test_reranker_client.py`, `test_evidence_quality.py` |
| [Response assembly](response-assembly.md) | `orchestrator/assembly.py`, `orchestrator/pipeline.py` | `test_assembly.py`, `test_pipeline.py` |
| [Evidence identity](evidence-identity.md) | `orchestrator/chunking/service.py`, `orchestrator/url_identity.py` | `test_chunking_service.py`, `test_url_identity.py`, `test_models.py` |
| [Degraded modes](degraded-modes.md) | `orchestrator/pipeline.py`, `orchestrator/discovery_stage.py`, `orchestrator/chunking/service.py`, `orchestrator/clients/` | `test_pipeline.py`, `test_discovery_stage.py`, `test_chunk_stage.py`, `test_chunking_service.py`, `test_reranker_client.py` |
| The whole path | `orchestrator/pipeline.py` | `test_investigation_flow.py` |

## Outcomes to preserve

A test without a path is in `orchestrator/tests/test_pipeline.py`.

| Outcome | How to check it | Proving test |
|---|---|---|
| Passages stay within the token budget and point to a citation | Search with a `token_budget` and compare it with `stats.tokens_returned` | `test_happy_path_returns_cited_budgeted_passages` |
| A verbatim passage equals the slice its offsets name | Search with `include_raw_markdown` and slice `cleaned_markdown` | `test_exact_chunks_receive_document_evidence_identity_and_section_heading` in `orchestrator/tests/test_chunking_service.py` |
| A chunk whose text does not match its offsets gets no `evidence_id` | Return a wrong offset from a stub chunker | `test_mismatched_or_unmarked_chunks_cannot_receive_evidence_ids` in `orchestrator/tests/test_chunking_service.py` |
| Document and evidence IDs do not depend on the order of results | Assemble the same chunks in two orders | `test_document_and_evidence_ids_do_not_depend_on_result_order` in `orchestrator/tests/test_assembly.py` |
| A reranker that is down gives passages with `stats.reranked` `false` | Stop the reranker and search | `test_reranker_down_degrades_not_fails` |
| A reranker stage timeout after a completed batch preserves completed scores and floor-scores the remainder | Run a multi-batch search where batch 2 hangs past `RERANKER_STAGE_TIMEOUT_S` and read `stats.reranked`, `stats.reranker_floor_filled` and `stats.reranker_batches_failed` | `test_reranker_stage_timeout_preserves_completed_batch_scores_through_run_search` |
| A reranker item without a valid finite numeric score rejects its batch instead of scoring `0.0` | Send missing, `null`, boolean, string or non-finite scores including on out-of-range and duplicate indexes | `test_invalid_score_on_any_item_rejects_entire_batch_and_logs_warning` in `orchestrator/tests/test_reranker_client.py` |
| Total chunking failure fails the call by name, and so does SearXNG when the browser backup brings nothing | Fail every page in chunking or stop SearXNG and search | `test_discovery_unavailable_raises_dependency_error`, `test_chunker_unavailable_raises_dependency_error`, `test_search_fails_when_searxng_is_stopped_and_the_browser_brings_nothing` in `orchestrator/tests/test_browser_backup.py` |
| Too few results open the browser once, enough results never | Rest every other source in the state, search, and read `stats.engine_contributions` | `test_too_few_results_open_the_browser_once_with_the_question` and `test_search_with_enough_results_never_opens_the_browser` in `orchestrator/tests/test_browser_backup.py` |
| A challenge in the browser is never answered and rests both ways to DuckDuckGo; a refusal of the engine leaves the browser free | Read `stats.resting_engines` after a refusal | `test_refusal_of_the_browser_is_reported_and_rests_it_and_duckduckgo` and `test_refusal_of_duckduckgo_leaves_the_browser_free_after_the_pause` in `orchestrator/tests/test_browser_backup.py` |
| A page that fails or times out during chunking costs only itself | Search with one healthy page beside slow, failing and malformed pages | `test_search_keeps_the_page_beside_a_slow_a_refused_and_a_malformed_one` in `orchestrator/tests/test_chunk_stage.py` |
| Failed engines are not reported as an empty web | Read `stats.reason` when `stats.unresponsive_engines` has entries | `test_engine_failure_without_results_is_provider_unavailable` |
| A source gets one request at a time, with its pause between two of them, whatever number of searches or processes ask | Read `sources`, `started_at` and `elapsed_ms` of the `discovery_request` lines of simultaneous searches | `test_searches_at_the_same_moment_never_share_a_source_and_keep_its_pause` and `test_two_services_on_one_state_never_share_a_source_and_keep_its_pause` in `orchestrator/tests/test_discovery_stage.py`, `test_one_of_two_processes_gets_a_provider_that_both_ask_for_at_once` in `orchestrator/tests/test_source_schedule.py` |
| A source that refuses rests for one hour, then six, then a day, also after a restart | Write a rest into the state, restart the orchestrator, search and read `stats.resting_engines` | `test_refusals_in_a_row_start_longer_rests_up_to_a_day` in `orchestrator/tests/test_source_schedule.py`, `test_restarted_service_keeps_the_rest_of_an_engine` in `orchestrator/tests/test_discovery_configuration.py` |
| SearXNG is never asked for a name that its `/config` does not list, while immediate reservations reuse cached `/config` within `SEARXNG_CONFIG_CACHE_TTL_S` and waited reservations refresh it | Take an engine out of `searxng/settings.yml` or remove it during a wait and search | `test_source_that_config_does_not_list_leaves_its_place_to_the_next_engine`, `test_source_that_disappears_during_the_wait_for_it_is_not_named`, `test_config_cache_hit_counts_for_immediate_expired_waited_and_zero_ttl` and `test_engine_disappearing_during_wait_shorter_than_cache_ttl_is_never_queried_and_refunds_allowance` in `orchestrator/tests/test_discovery_stage.py` |
| SQLite schedule integrity checks run once per opened or replaced file, and abandoned reservations refund allowance counts | Inspect SQLite queries across polls and release with `sent=False` vs `sent=True` | `test_sqlite_initialization_and_quick_check_run_once_across_repeated_polls`, `test_same_instance_recovers_from_corruption_and_reinitializes` and `test_abandoned_reservation_refunds_allowance_while_keeping_pause` in `orchestrator/tests/test_source_schedule.py` |
| An answer without a word of the question is dropped and reported | Answer from a fake SearXNG with ten unrelated results of one engine | `test_off_topic_answer_is_dropped_and_reported` and `test_url_that_another_source_also_found_stays` in `orchestrator/tests/test_discovery_stage.py` |
| The shipped configuration searches without a key | Search with every key of a search service blank | `test_searxng_settings_hold_no_key` and `test_shipped_configuration_searches_without_a_key` in `orchestrator/tests/test_discovery_configuration.py` |
| Weak chunks do not fill the answer | Search for something no page answers | `test_relevance_floor_returns_fewer_passages_instead_of_padding_weak_chunks` |
| A request cannot widen the operator's domain list | Set `ALLOWLIST_ONLY` and name another domain | `test_operator_allowlist_only_intersects_request_domains` |
| Simultaneous searches keep their own statistics | Run two searches at once | `test_concurrent_searches_keep_fetch_and_reranker_stats_request_owned` |
| Multilingual and CJK queries prefer matching URLs and chunks over equal-score unrelated candidates | Run URL selection and >50-candidate pre-filtering across CJK, Kana, Hangul, Cyrillic, Arabic and accented Latin queries | `test_selection_ranks_multilingual_matching_url_above_equal_score_unrelated` in `orchestrator/tests/test_selection.py`, `test_prefilter_retains_multilingual_matching_chunk_above_fifty_candidates` in `orchestrator/tests/test_prefilter.py` |

## Surface

Search has no entry point of its own; [Agent interface](../agent-interface/README.md) lists the entry points that reach it: `POST /v1/search`, `POST /search` and the MCP tool `web_search`.

## Architectural decisions

- [SearXNG runs unmodified behind an HTTP interface](../../adr/0100-searxng-runs-unmodified.md)
- [SearXNG serves its results as JSON](../../adr/0101-searxng-serves-json.md)
- [API-backed engines are the operator's choice](../../adr/0103-api-backed-engines-are-the-operators-choice.md)
- [Engine failures are not an empty result](../../adr/0105-engine-failures-are-not-an-empty-result.md)
- [SearXNG requests carry a loopback client address](../../adr/0106-searxng-requests-carry-a-loopback-client-address.md)
- [The SearXNG limiter passes the container address range](../../adr/0107-the-searxng-limiter-passes-the-container-range.md)
- [The URL count is capped before crawling](../../adr/0110-the-url-count-is-capped-before-crawling.md)
- [A missing score becomes a rank score](../../adr/0111-a-missing-score-becomes-a-rank-score.md)
- [The merge keeps the best upstream score](../../adr/0112-the-merge-keeps-the-best-upstream-score.md)
- [URL ranking adds a quarter of the lexical score](../../adr/0113-url-ranking-adds-a-quarter-of-the-lexical-score.md)
- [Selection favors different engines and domains](../../adr/0114-selection-favors-different-engines-and-domains.md)
- [A search continues with the pages it can read](../../adr/0115-a-search-continues-with-the-pages-it-can-read.md)
- [trafilatura cleans pages before chunking](../../adr/0116-trafilatura-cleans-pages-before-chunking.md)
- [Only pages with equal full text are duplicates](../../adr/0117-only-pages-with-equal-full-text-are-duplicates.md)
- [At most 50 chunks reach the reranker](../../adr/0118-at-most-50-chunks-reach-the-reranker.md)
- [The pre-filter scores words and keeps every page](../../adr/0119-the-pre-filter-scores-words-and-keeps-every-page.md)
- [Relevance is judged against the original query](../../adr/0120-relevance-is-judged-against-the-original-query.md)
- [Chunks without a score get a floor score](../../adr/0121-chunks-without-a-score-get-a-floor-score.md)
- [Discovery and chunking failures fail the call, reranking failures do not](../../adr/0122-discovery-and-chunking-fail-the-call-reranking-does-not.md)
- [A page the chunker fails on is skipped](../../adr/0123-a-page-the-chunker-refuses-is-skipped.md)
- [Search does not retry a failed stage](../../adr/0124-search-does-not-retry-a-failed-stage.md)
- [The response is limited by tokens](../../adr/0125-the-response-is-limited-by-tokens.md)
- [The relevance floor is strict and applies only to reranked scores](../../adr/0126-the-relevance-floor-is-strict.md)
- [The evidence-quality gate is off by default](../../adr/0127-the-evidence-quality-gate-is-off-by-default.md)
- [Evidence, diagnostics and raw Markdown have separate limits](../../adr/0128-evidence-diagnostics-and-raw-markdown-have-separate-limits.md)
- [URL diagnostics keep selected URLs first](../../adr/0129-url-diagnostics-keep-selected-urls-first.md)
- [Statistics belong to one request](../../adr/0130-statistics-belong-to-one-request.md)
- [An empty search is a successful response with a reason](../../adr/0131-an-empty-search-is-a-successful-response-with-a-reason.md)
- [Search keeps no index and stores no page](../../adr/0132-search-keeps-no-index.md)
- [A search returns evidence, not prose](../../adr/0133-a-search-returns-evidence-not-prose.md)
- [A document ID hashes the final URL and the full cleaned Markdown](../../adr/0134-a-document-id-hashes-the-url-and-the-full-text.md)
- [Only a verified exact slice gets an evidence ID](../../adr/0135-only-a-verified-exact-slice-gets-an-evidence-id.md)
- [Citation metadata keeps its source and its conflicts](../../adr/0136-citation-metadata-keeps-its-source-and-conflicts.md)
- [Raw Markdown is matched to citations by source ID](../../adr/0137-raw-markdown-is-matched-by-source-id.md)
- [The pipeline alone resolves request limits](../../adr/0138-the-pipeline-alone-resolves-request-limits.md)
- [Three search profiles name preset limits](../../adr/0139-three-search-profiles-name-preset-limits.md)
- [A search keeps the pages it split in time](../../adr/0140-a-search-keeps-the-pages-it-split-in-time.md)
- [Search asks program interfaces and three engines without a key](../../adr/0141-search-asks-program-interfaces-and-three-engines.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](../../adr/0142-requests-are-spaced-and-refusals-start-growing-rests.md)
- [Off-topic answers are dropped](../../adr/0143-off-topic-answers-are-dropped.md)
- [Engines are reached through SearXNG, and one of them also through a browser](../../adr/0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md)
- [The caller names the topic](../../adr/0145-the-caller-names-the-topic.md)
- [A page is simplified before its text is extracted](../../adr/0146-a-page-is-simplified-before-its-text-is-extracted.md)

## Topics

- [Discovery and engines](discovery-and-engines.md): the sources, their pauses and rests, the steps of discovery, the off-topic rule and the merge of results.
- [Browser backup](browser-backup.md): when DuckDuckGo is opened in a real browser, what is read from its result page, and what a refusal does.
- [URL selection](url-selection.md): which URLs are read, the per-domain limit and the URL diagnostics.
- [Cleaning and deduplication](cleaning-and-deduplication.md): how a page becomes the Markdown that is cited.
- [Citation metadata](citation-metadata.md): where titles, dates and authors come from.
- [Passage selection and reranking](passage-selection-and-reranking.md): the pre-filter, the reranker, the relevance floor and the evidence-quality gate.
- [Response assembly](response-assembly.md): limits, token budget, citations, raw Markdown and what a search keeps.
- [Evidence identity](evidence-identity.md): exact slices, `document_id` and `evidence_id`.
- [Degraded modes](degraded-modes.md): what each failure does to the response, and the reason codes.
