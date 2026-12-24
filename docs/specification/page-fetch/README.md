# Page fetch
[System specification](../README.md)

How Thorondor reads pages whose URLs the caller already knows. Read this page before you change fetch outcomes, capabilities, content limits or the Crawl4AI client. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- One typed outcome for each of the one to four URLs of a fetch, and its retryability.
- The client that asks Crawl4AI for a page. Search, site map and site crawl use the same client and the same outcomes.
- The [machine-readable addresses](crawl4ai-client.md#machine-readable-addresses) at which questions of Stack Exchange sites and READMEs of GitHub repositories are read.

It does not own the URL check ([URL safety](../url-safety/README.md)), the Markdown cleaner and evidence identity ([Search](../search/README.md)), the robots parser ([Site crawl](../site-crawl/README.md)), or the request and response fields ([Agent interface](../agent-interface/README.md)).

## How it behaves

1. `run_fetch` in `orchestrator/fetch_pipeline.py` takes a fetch slot and works under `FETCH_ROUTE_DEADLINE_S`. A request without a free slot, or past the deadline, fails as a whole.
2. Each URL passes the URL check, or ends as `unsafe_target` without a request to the crawler.
3. Every allowed page is fetched live as a [requested page](crawl4ai-client.md#identities) by the [Crawl4AI client](crawl4ai-client.md), within the [content limits](capabilities-and-content-limits.md). When the request asks for `markdown` and not `raw_html`, a question of a Stack Exchange site and the page of a GitHub repository are read at their [machine-readable address](crawl4ai-client.md#machine-readable-addresses) first.
4. Each URL gets one [outcome](fetch-outcomes.md). A failed URL does not affect the others.
5. The result carries what the request asked for: [capabilities](capabilities-and-content-limits.md).

## Where to change it

| Change | Start in |
|---|---|
| The order of checks, the size limit and response wiring | `orchestrator/fetch_pipeline.py` |
| The Crawl4AI request, crawl slots, classification of a page | `orchestrator/clients/crawl4ai_client.py` |
| Which pages are read at a machine-readable address, and the Markdown built from the answer | `orchestrator/site_addresses.py` |

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Fetch outcomes](fetch-outcomes.md) | `orchestrator/fetch_pipeline.py`, `orchestrator/clients/crawl4ai_client.py` | `orchestrator/tests/test_fetch_pipeline.py`, `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_page_text.py` |
| [Crawl4AI client](crawl4ai-client.md) | `orchestrator/clients/crawl4ai_client.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_request_identity.py`, `orchestrator/tests/test_http_client_reuse.py` |
| [Machine-readable addresses](crawl4ai-client.md#machine-readable-addresses) | `orchestrator/site_addresses.py`, `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/pipeline.py` | `orchestrator/tests/test_site_addresses.py`, `orchestrator/tests/test_site_api.py`, `orchestrator/tests/test_request_identity.py`, `orchestrator/tests/test_settings.py` |
| [Capabilities and content limits](capabilities-and-content-limits.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |

The [verification playbook](../../agents/verify.md) has the live checks.

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A URL that fails the URL check is never sent to the crawler | Fetch a private address and read `unsafe_target` | `test_fetch_rejects_unsafe_targets_without_dispatch` in `orchestrator/tests/test_fetch_pipeline.py` |
| A page behind an unsafe redirect is not accepted as content | Redirect a page to a refused address and read `unsafe_redirect` | `test_unsafe_redirect_takes_precedence_over_page_classification` in `orchestrator/tests/test_crawl4ai_client.py` |
| A fetch and a search open their pages like a browser | Fetch `https://httpbin.org/user-agent` and read a Chrome | `test_fetch_opens_its_pages_like_a_browser` and `test_search_opens_the_pages_it_found_like_a_browser` in `orchestrator/tests/test_request_identity.py` |
| A site map and a site crawl name the crawler in every request | Crawl `https://httpbin.org/user-agent` and read `CRAWLER_USER_AGENT` | `test_site_operation_names_the_crawler_in_every_request` in `orchestrator/tests/test_request_identity.py` |
| A question and a README are returned with their normal address | Fetch `https://stackoverflow.com/questions/231767` and `https://github.com/searxng/searxng`, and read `retrieval_method` `site_api` and `final_url` | `test_fetch_returns_the_text_of_a_site_api_under_the_normal_address` in `orchestrator/tests/test_site_api.py` |
| A machine-readable address that fails costs no page | Fetch `https://github.com/searxng/no-such-repository-here` and read `retrieval_method` `crawl4ai_browser` | `test_failed_address_leads_to_the_normal_page_after_one_attempt` and `test_address_that_never_answers_leaves_the_normal_page_ten_seconds` in `orchestrator/tests/test_site_api.py` |
| A request that needs the page itself reads the page | Fetch a question with `raw_html` | `test_fetch_that_asks_for_more_than_the_text_reads_the_normal_page` in `orchestrator/tests/test_site_api.py` |
| A slow URL does not cost the finished ones | Fetch a fast page and one that never answers | `test_finished_pages_are_kept_when_another_page_never_ends` in `orchestrator/tests/test_crawl4ai_client.py` |
| The text of a page arrives whole | Fetch `https://docs.python.org/3/library/asyncio-task.html`: the first example holds `await asyncio.sleep(1)`, and no sentence ends in `...` before its end | `test_long_paragraphs_headings_and_commands_of_a_page_arrive_whole` in `orchestrator/tests/test_page_text.py` |
| A page read again has the same text | Fetch one page of the OpenZFS documentation eight times and compare the lengths | `test_a_page_keeps_its_text_however_often_it_is_read` in `orchestrator/tests/test_page_text.py` |
| Code inside a sentence keeps its words | Fetch `https://www.postgresql.org/docs/current/sql-select.html`: the text holds `TABLESAMPLE sampling_method ( argument [, ...] ) [ REPEATABLE ( seed ) ]` | `test_words_marked_inside_inline_code_stay_in_their_place` in `orchestrator/tests/test_page_text.py` |
| Text that a page adds just after it has loaded arrives | Fetch `https://www.mongodb.com/docs/manual/tutorial/query-documents/`: the text holds its code samples | `test_a_requested_page_gets_a_second_to_add_its_text` in `orchestrator/tests/test_request_identity.py` |
| A code block that arrives has its lines and stands on its own, whatever surrounds it | Fetch `https://neon.com/postgresql/18/asynchronous-io` and `https://laravel.com/docs/12.x/routing`: their examples are fenced blocks with their line breaks | `test_code_arrives_line_by_line_whatever_surrounds_it` in `orchestrator/tests/test_page_text.py` |
| A page is judged by the size of what is returned | Fetch a page with much markup and little text | `test_five_megabyte_page_is_judged_by_the_size_of_its_text` in `orchestrator/tests/test_fetch_pipeline.py` |
| A fetch reads live without creating cache files | Fetch the same URL twice and inspect the working directory | `test_fetch_reads_live_without_creating_cache_files` in `orchestrator/tests/test_fetch_pipeline.py` |

## Surface

Page fetch has no entry point of its own; `POST /v1/fetch` and the MCP tool `web_fetch` reach this capability and are owned by [Agent interface](../agent-interface/README.md).

## Architectural decisions

- [Crawl4AI fetches every page](../../adr/0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [An unsupported capability is an outcome](../../adr/0205-an-unsupported-capability-is-an-outcome.md)
- [Challenges and empty shells are not content](../../adr/0206-challenges-and-empty-shells-are-not-content.md)
- [Crawl4AI Markdown replaces empty cleaned text](../../adr/0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
- [Only four response headers are kept](../../adr/0209-only-four-response-headers-are-kept.md)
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
