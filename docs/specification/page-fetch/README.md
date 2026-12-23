# Page fetch
[System specification](../README.md)

How Thorondor reads pages whose URLs the caller already knows. Read this page before you change fetch outcomes, structured extraction, the page cache, change detection, target watches or the Crawl4AI client. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- One typed outcome for each of the one to four URLs of a fetch, and its retryability.
- The client that asks Crawl4AI for a page. Search, site map and site crawl use the same client and the same outcomes.
- The [machine-readable addresses](crawl4ai-client.md#machine-readable-addresses) at which questions of Stack Exchange sites and READMEs of GitHub repositories are read.
- Structured output: links, tables, JSON-LD, and an object that matches a caller's schema.
- The page cache: its SQLite database, its retention and its maintenance command.
- The comparison of a page with its stored version, and target watches.

It does not own the URL check ([URL safety](../url-safety/README.md)), the Markdown cleaner and evidence identity ([Search](../search/README.md)), the robots parser ([Site crawl](../site-crawl/README.md)), or the request and response fields ([Agent interface](../agent-interface/README.md)).

## How it behaves

1. `run_fetch` in `orchestrator/fetch_pipeline.py` takes a fetch slot and works under `FETCH_ROUTE_DEADLINE_S`. A request without a free slot, or past the deadline, fails as a whole.
2. Each URL passes the URL check, or ends as `unsafe_target` without a request to the crawler.
3. When the operator turned the cache on, a usable stored page is returned from the [page cache](page-cache.md).
4. Every other page is opened as a [requested page](crawl4ai-client.md#identities) by the [Crawl4AI client](crawl4ai-client.md), within the [content limits](capabilities-and-content-limits.md). When the request asks only for text, a question of a Stack Exchange site and the page of a GitHub repository are read at their [machine-readable address](crawl4ai-client.md#machine-readable-addresses) first.
5. Each URL gets one [outcome](fetch-outcomes.md). A failed URL does not affect the others.
6. The result carries what the request asked for: [capabilities](capabilities-and-content-limits.md), [structured formats](structured-formats.md) and [schema extraction](schema-extraction.md).
7. A page served through the cache also reports its [change](change-detection.md) and the state of a [target watch](target-watches.md).

Structured output and the cache exclude each other: a request with a structured format is always fetched live, without `change`, `diff` or a working watch.

## Where to change it

| Change | Start in |
|---|---|
| The order of checks, the size limit, cache use and response trimming | `orchestrator/fetch_pipeline.py` |
| The Crawl4AI request, crawl slots, classification of a page | `orchestrator/clients/crawl4ai_client.py` |
| Which pages are read at a machine-readable address, and the Markdown built from the answer | `orchestrator/site_addresses.py` |
| Links, tables and JSON-LD | `orchestrator/structured_extraction.py` |
| The accepted schema and its limits | `orchestrator/schema_contract.py` |
| The prompt and the model call | `orchestrator/clients/structured_extractor.py` |
| The evidence check of the values that the model proposes | `orchestrator/schema_extraction.py` |
| Storage, key, retention and the maintenance command | `orchestrator/page_cache.py` |
| Line comparison | `orchestrator/diffing.py` |
| Target lookup and the watch condition | `orchestrator/target_watch.py` |

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Fetch outcomes](fetch-outcomes.md) | `orchestrator/fetch_pipeline.py`, `orchestrator/clients/crawl4ai_client.py` | `orchestrator/tests/test_fetch_pipeline.py`, `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_page_text.py` |
| [Crawl4AI client](crawl4ai-client.md) | `orchestrator/clients/crawl4ai_client.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_request_identity.py`, `orchestrator/tests/test_http_client_reuse.py` |
| [Machine-readable addresses](crawl4ai-client.md#machine-readable-addresses) | `orchestrator/site_addresses.py`, `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/pipeline.py` | `orchestrator/tests/test_site_addresses.py`, `orchestrator/tests/test_site_api.py`, `orchestrator/tests/test_request_identity.py`, `orchestrator/tests/test_settings.py` |
| [Capabilities and content limits](capabilities-and-content-limits.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| [Structured formats](structured-formats.md) | `orchestrator/structured_extraction.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_structured_extraction.py`, `orchestrator/tests/test_models.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| [Schema extraction](schema-extraction.md) | `orchestrator/schema_contract.py`, `orchestrator/clients/structured_extractor.py`, `orchestrator/schema_extraction.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_schema_contract.py`, `orchestrator/tests/test_structured_extractor_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| [Page cache](page-cache.md) | `orchestrator/page_cache.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_page_cache.py` |
| [Cache maintenance command](cache-maintenance.md) | `orchestrator/page_cache.py` | `orchestrator/tests/test_page_cache.py` for the operations; no test runs the command |
| [Change detection](change-detection.md) | `orchestrator/diffing.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_bounded_diff.py`, `orchestrator/tests/test_page_cache.py` |
| [Target watches](target-watches.md) | `orchestrator/target_watch.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_target_watch.py` |

The [verification playbook](../../agents/verify.md) has the live checks. The server with faked dependencies runs with the cache off, so check cache states, changes and watches in the full stack with `PAGE_CACHE_ENABLED=true`.

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A URL that fails the URL check is never sent to the crawler | Fetch a private address and read `unsafe_target` | `test_fetch_rejects_unsafe_targets_without_dispatch` in `orchestrator/tests/test_fetch_pipeline.py` |
| A page behind an unsafe redirect is not accepted as content | Redirect a page to a refused address and read `unsafe_redirect` | `test_unsafe_redirect_takes_precedence_over_page_classification` in `orchestrator/tests/test_crawl4ai_client.py` |
| A fetch and a search open their pages like a browser | Fetch `https://httpbin.org/user-agent` and read a Chrome | `test_fetch_opens_its_pages_like_a_browser` and `test_search_opens_the_pages_it_found_like_a_browser` in `orchestrator/tests/test_request_identity.py` |
| A site map, a site crawl and a crawl job name the crawler in every request | Crawl `https://httpbin.org/user-agent` and read `CRAWLER_USER_AGENT` | `test_site_operation_names_the_crawler_in_every_request` in `orchestrator/tests/test_request_identity.py` |
| A question and a README are returned with their normal address | Fetch `https://stackoverflow.com/questions/231767` and `https://github.com/searxng/searxng`, and read `retrieval_method` `site_api` and `final_url` | `test_fetch_returns_the_text_of_a_site_api_under_the_normal_address` in `orchestrator/tests/test_site_api.py` |
| A machine-readable address that fails costs no page | Fetch `https://github.com/searxng/no-such-repository-here` and read `retrieval_method` `crawl4ai_browser` | `test_failed_address_leads_to_the_normal_page_after_one_attempt` and `test_address_that_never_answers_leaves_the_normal_page_ten_seconds` in `orchestrator/tests/test_site_api.py` |
| A request that needs the page itself reads the page | Fetch a question with `raw_html`, a structured format or a watch | `test_fetch_that_asks_for_more_than_the_text_reads_the_normal_page` in `orchestrator/tests/test_site_api.py` |
| A slow URL does not cost the finished ones | Fetch a fast page and one that never answers | `test_finished_pages_are_kept_when_another_page_never_ends` in `orchestrator/tests/test_crawl4ai_client.py` |
| The text of a page arrives whole | Fetch `https://docs.python.org/3/library/asyncio-task.html`: the first example holds `await asyncio.sleep(1)`, and no sentence ends in `...` before its end | `test_long_paragraphs_headings_and_commands_of_a_page_arrive_whole` in `orchestrator/tests/test_page_text.py` |
| A page read again has the same text | Fetch one page of the OpenZFS documentation eight times and compare the lengths | `test_a_page_keeps_its_text_however_often_it_is_read` in `orchestrator/tests/test_page_text.py` |
| Code inside a sentence keeps its words | Fetch `https://www.postgresql.org/docs/current/sql-select.html`: the text holds `TABLESAMPLE sampling_method ( argument [, ...] ) [ REPEATABLE ( seed ) ]` | `test_words_marked_inside_inline_code_stay_in_their_place` in `orchestrator/tests/test_page_text.py` |
| Text that a page adds just after it has loaded arrives | Fetch `https://www.mongodb.com/docs/manual/tutorial/query-documents/`: the text holds its code samples | `test_a_requested_page_gets_a_second_to_add_its_text` in `orchestrator/tests/test_request_identity.py` |
| A code block that arrives has its lines and stands on its own, whatever surrounds it | Fetch `https://neon.com/postgresql/18/asynchronous-io` and `https://laravel.com/docs/12.x/routing`: their examples are fenced blocks with their line breaks | `test_code_arrives_line_by_line_whatever_surrounds_it` in `orchestrator/tests/test_page_text.py` |
| A page is judged by the size of what is returned | Fetch a page with much markup and little text | `test_five_megabyte_page_is_judged_by_the_size_of_its_text` in `orchestrator/tests/test_fetch_pipeline.py` |
| A bot check is reported and yields no structured data | Fetch a challenge page with `structured_formats` | `test_failed_fetch_never_extracts_or_addresses_challenge_content` in `orchestrator/tests/test_fetch_pipeline.py` |
| Model values without exact evidence are refused | Return a value whose excerpt does not contain it | `test_fetch_rejects_evidence_that_does_not_contain_its_value` in `orchestrator/tests/test_fetch_pipeline.py` |
| Any schema or evidence failure removes all model data | Return a property that the schema does not name | `test_fetch_reports_schema_and_evidence_failures_without_trusting_model_output` in `orchestrator/tests/test_fetch_pipeline.py` |
| A structured request neither reads nor writes the cache | Send it twice with the cache on and count the fetches | `test_structured_extraction_bypasses_cache_without_persisting_results` in `orchestrator/tests/test_page_cache.py` |
| Nothing is stored by default | Fetch with the default settings and look for the file | `test_default_disabled_cache_creates_no_database` in `orchestrator/tests/test_page_cache.py` |
| Search does not use the page cache | Search with a cache that fails on any access | `test_default_search_never_accesses_page_cache` in `orchestrator/tests/test_page_cache.py` |
| A stored page is not returned when the URL check refuses it | Add its host to `DOMAIN_BLOCKLIST` between two fetches and read `unsafe_target` | `test_stored_page_is_still_checked_against_the_url_rules` in `orchestrator/tests/test_page_cache.py` |
| A failed refresh does not replace the stored page | Fail a forced refresh, then fetch again | `test_failed_refresh_does_not_report_change_or_replace_cached_page` in `orchestrator/tests/test_page_cache.py` |
| Retention ends without a read | Store a page with a short retention and wait | `test_retention_worker_removes_untouched_records` in `orchestrator/tests/test_page_cache.py` |
| A watch fires on the target's transition and not on other changes | Change an advertisement, then the target | `test_watch_ignores_ads_and_triggers_only_target_transition` in `orchestrator/tests/test_target_watch.py` |
| A watch in doubt does not fire | Remove the target, duplicate it, then fail the fetch | `test_watch_missing_ambiguous_removed_and_fetch_failure_fail_closed` in `orchestrator/tests/test_target_watch.py` |

## Surface

`POST /v1/fetch` and the MCP tool `web_fetch` reach this capability; the [Agent interface](../agent-interface/README.md) lists them with their fields and errors. With the page cache on, such a fetch writes stored pages and watch states, and may start a background refresh. The capability's own entry points are the three forms of its [maintenance command](cache-maintenance.md):

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `python -m orchestrator.page_cache --path <file> stats` | Access to the orchestrator container or to the database file | Opens the database: creates a missing file, deletes expired pages, sets an unreadable file aside | JSON with `bytes`, `entries` and `target_snapshots`; exit code `0` |
| `python -m orchestrator.page_cache --path <file> clear-url <URL>` | As above | As above, and deletes every stored page of the URL with its watch history | JSON with `deleted`; exit code `0` |
| `python -m orchestrator.page_cache --path <file> cleanup` | As above | As above, for expired pages only | JSON with `deleted`; exit code `0` |

## Architectural decisions

- [Crawl4AI fetches every page](../../adr/0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [An unsupported capability is an outcome](../../adr/0205-an-unsupported-capability-is-an-outcome.md)
- [Challenges and empty shells are not content](../../adr/0206-challenges-and-empty-shells-are-not-content.md)
- [Crawl4AI Markdown replaces empty cleaned text](../../adr/0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
- [Only four response headers are kept](../../adr/0209-only-four-response-headers-are-kept.md)
- [Structured values point to their source](../../adr/0210-structured-values-point-to-their-source.md)
- [Conflicting structured formats are refused](../../adr/0211-conflicting-structured-formats-are-refused.md)
- [JSON-LD returns only articles and products](../../adr/0212-json-ld-returns-only-articles-and-products.md)
- [Structured requests bypass the page cache](../../adr/0213-structured-requests-bypass-the-page-cache.md)
- [Model output needs exact evidence](../../adr/0214-model-output-needs-exact-evidence.md)
- [Schema extraction is all or nothing](../../adr/0215-schema-extraction-is-all-or-nothing.md)
- [Extraction schemas use a small closed subset](../../adr/0216-extraction-schemas-use-a-small-closed-subset.md)
- [Schema extraction uses the planner's model](../../adr/0217-schema-extraction-uses-the-planners-model.md)
- [Extraction model calls have fixed limits](../../adr/0218-extraction-model-calls-have-fixed-limits.md)
- [Structured payloads are shortened to fit the response](../../adr/0219-structured-payloads-are-shortened-to-fit-the-response.md)
- [The page cache is opt-in and serves only known-URL fetches](../../adr/0220-the-page-cache-is-opt-in.md)
- [A cache key describes the stored content](../../adr/0221-a-cache-key-describes-the-stored-content.md)
- [A stored page does not skip the policy checks](../../adr/0222-a-stored-page-does-not-skip-the-policy-checks.md)
- [Only content and removals are stored](../../adr/0223-only-content-and-removals-are-stored.md)
- [Cache retention is absolute](../../adr/0224-cache-retention-is-absolute.md)
- [Stale pages are returned only on request](../../adr/0225-stale-pages-are-returned-only-on-request.md)
- [One refresh per cache key](../../adr/0226-one-refresh-per-cache-key.md)
- [A refresh fetches the whole page](../../adr/0227-a-refresh-fetches-the-whole-page.md)
- [An unreadable cache database is set aside](../../adr/0228-an-unreadable-cache-database-is-set-aside.md)
- [Cache maintenance is a local command](../../adr/0229-cache-maintenance-is-a-local-command.md)
- [A page change compares text and status](../../adr/0230-a-page-change-compares-text-and-status.md)
- [Page diffs stop at fixed limits](../../adr/0231-page-diffs-stop-at-fixed-limits.md)
- [A watch fires only on the declared transition](../../adr/0232-a-watch-fires-only-on-the-declared-transition.md)
- [Watch targets are declarative](../../adr/0233-watch-targets-are-declarative.md)
- [A watch keeps its last found state](../../adr/0234-a-watch-keeps-its-last-found-state.md)
- [A page waits for its slots until the batch deadline](../../adr/0236-a-page-waits-for-its-slots-until-the-batch-deadline.md)
- [The size limit counts what is returned](../../adr/0237-the-size-limit-counts-what-is-returned.md)
- [A requested page and a site crawler have two identities](../../adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
- [Some sites are read at their machine-readable address](../../adr/0239-some-sites-are-read-at-their-machine-readable-address.md)
- [A browser session ends after 25 pages](../../adr/0240-a-browser-session-ends-after-25-pages.md)
- [Pages are opened with the reduced browser](../../adr/0241-pages-are-opened-with-the-reduced-browser.md)
- [The text of a page comes from its rendered HTML](../../adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)
- [A short text file is content](../../adr/0243-a-short-text-file-is-content.md)

## Topics

- [Fetch outcomes](fetch-outcomes.md): what each outcome means, when it occurs and whether to retry.
- [Crawl4AI client](crawl4ai-client.md): the request, its two identities, the machine-readable addresses, the slots and the batch deadline.
- [Capabilities and content limits](capabilities-and-content-limits.md): what each capability changes and how much of a page is kept.
- [Structured formats](structured-formats.md): the request rules, and links, tables and JSON-LD.
- [Schema extraction](schema-extraction.md): the accepted schema, the model call and the evidence check.
- [Page cache](page-cache.md): when a page is stored, returned and deleted.
- [Cache maintenance command](cache-maintenance.md): inspecting the cache and deleting pages from it.
- [Change detection](change-detection.md): the page states and the bounded difference.
- [Target watches](target-watches.md): one element, one declared transition.
