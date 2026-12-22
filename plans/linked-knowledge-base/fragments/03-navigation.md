# Navigation rows of ticket 03

## docs/README.md

| If you need to… | Start here |
|---|---|
| Know what the outcome of a fetched URL means and whether to retry | [Fetch outcomes](specification/page-fetch/fetch-outcomes.md) |
| Turn on, inspect or clear the page cache | [Page cache](specification/page-fetch/page-cache.md), [Cache maintenance command](specification/page-fetch/cache-maintenance.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change what a page fetch returns, the page cache or a target watch".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a fetch outcome, a content limit or the request to Crawl4AI | [Fetch outcomes](specification/page-fetch/fetch-outcomes.md), [Crawl4AI client](specification/page-fetch/crawl4ai-client.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| Change structured output or schema extraction | [Structured formats](specification/page-fetch/structured-formats.md), [Schema extraction](specification/page-fetch/schema-extraction.md) | `orchestrator/structured_extraction.py`, `orchestrator/schema_contract.py`, `orchestrator/clients/structured_extractor.py` | `orchestrator/tests/test_structured_extraction.py`, `orchestrator/tests/test_schema_contract.py`, `orchestrator/tests/test_structured_extractor_client.py`, `orchestrator/tests/test_fetch_pipeline.py` |
| Change the page cache or its maintenance command | [Page cache](specification/page-fetch/page-cache.md), [Cache maintenance command](specification/page-fetch/cache-maintenance.md) | `orchestrator/page_cache.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_page_cache.py` |
| Change how a page change or a target watch is decided | [Change detection](specification/page-fetch/change-detection.md), [Target watches](specification/page-fetch/target-watches.md) | `orchestrator/diffing.py`, `orchestrator/target_watch.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_bounded_diff.py`, `orchestrator/tests/test_target_watch.py`, `orchestrator/tests/test_page_cache.py` |

## docs/specification/README.md

Step 3 of the journey "An agent reads pages it knows" can link the exact topics:

3. It returns one [typed outcome](page-fetch/fetch-outcomes.md) per URL, from the [page cache](page-fetch/page-cache.md) when the cache is enabled and holds a usable copy, and from a live fetch otherwise.

## docs/specification/implementation.md

No new row. The eight source paths of this capability are mapped.

## docs/specification/references.md

No row. This capability uses no external material of its own.

## docs/adr/README.md

### Page fetch

- [Crawl4AI fetches every page](0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](0201-a-failed-url-does-not-fail-the-batch.md)
- [One configured crawler identity](0202-one-configured-crawler-identity.md)
- [Crawl slots per process and per host](0203-crawl-slots-per-process-and-per-host.md)
- [A fetch asks Crawl4AI to check robots rules](0204-a-fetch-asks-crawl4ai-to-check-robots-rules.md)
- [An unsupported capability is an outcome](0205-an-unsupported-capability-is-an-outcome.md)
- [Challenges and empty shells are not content](0206-challenges-and-empty-shells-are-not-content.md)
- [Crawl4AI Markdown replaces empty cleaned text](0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
- [Oversized pages are rejected](0208-oversized-pages-are-rejected.md)
- [Only four response headers are kept](0209-only-four-response-headers-are-kept.md)
- [Structured values point to their source](0210-structured-values-point-to-their-source.md)
- [Conflicting structured formats are refused](0211-conflicting-structured-formats-are-refused.md)
- [JSON-LD returns only articles and products](0212-json-ld-returns-only-articles-and-products.md)
- [Structured requests bypass the page cache](0213-structured-requests-bypass-the-page-cache.md)
- [Model output needs exact evidence](0214-model-output-needs-exact-evidence.md)
- [Schema extraction is all or nothing](0215-schema-extraction-is-all-or-nothing.md)
- [Extraction schemas use a small closed subset](0216-extraction-schemas-use-a-small-closed-subset.md)
- [Schema extraction uses the planner's model](0217-schema-extraction-uses-the-planners-model.md)
- [Extraction model calls have fixed limits](0218-extraction-model-calls-have-fixed-limits.md)
- [Structured payloads are shortened to fit the response](0219-structured-payloads-are-shortened-to-fit-the-response.md)
- [The page cache is opt-in and serves only known-URL fetches](0220-the-page-cache-is-opt-in.md)
- [A cache key describes the stored content](0221-a-cache-key-describes-the-stored-content.md)
- [A stored page does not skip the policy checks](0222-a-stored-page-does-not-skip-the-policy-checks.md)
- [Only content and removals are stored](0223-only-content-and-removals-are-stored.md)
- [Cache retention is absolute](0224-cache-retention-is-absolute.md)
- [Stale pages are returned only on request](0225-stale-pages-are-returned-only-on-request.md)
- [One refresh per cache key](0226-one-refresh-per-cache-key.md)
- [A refresh fetches the whole page](0227-a-refresh-fetches-the-whole-page.md)
- [An unreadable cache database is set aside](0228-an-unreadable-cache-database-is-set-aside.md)
- [Cache maintenance is a local command](0229-cache-maintenance-is-a-local-command.md)
- [A page change compares text and status](0230-a-page-change-compares-text-and-status.md)
- [Page diffs stop at fixed limits](0231-page-diffs-stop-at-fixed-limits.md)
- [A watch fires only on the declared transition](0232-a-watch-fires-only-on-the-declared-transition.md)
- [Watch targets are declarative](0233-watch-targets-are-declarative.md)
- [A watch keeps its last found state](0234-a-watch-keeps-its-last-found-state.md)
- [Thorondor schedules no watch](0235-thorondor-schedules-no-watch.md)

## docs/specification/stories.md

No row. This capability has no product contract.
