# Ticket 02: rows for the shared pages

Links are relative to the target page of each heading.

## docs/README.md

| If you need to… | Start here |
|---|---|
| Know what a search returns when a service is down | [Degraded modes](specification/search/degraded-modes.md) |
| Check that a passage quotes its page exactly | [Evidence identity](specification/search/evidence-identity.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the rows "Change how a query becomes ranked, cited passages" and "Change the search engines".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change how a query becomes ranked, cited passages | [Search](specification/search/README.md) | `orchestrator/pipeline.py` and the files its table `Where to change it` names | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_investigation_flow.py` |
| Change how a query is split into sub-queries | [Query planning](specification/search/query-planning.md) | `orchestrator/clients/planner.py` | `orchestrator/tests/test_planner.py` |
| Change the search engines, or what is read from SearXNG | [Discovery and engines](specification/search/discovery-and-engines.md) | `searxng/settings.yml` and its copy `thorondor_cli/assets/searxng/settings.yml`, `orchestrator/clients/searxng_client.py`, `orchestrator/merge.py`, `orchestrator/normalize.py` | `orchestrator/tests/test_searxng_client.py`, `orchestrator/tests/test_merge.py`, the release guard |
| Change which URLs a search reads | [URL selection](specification/search/url-selection.md) | `orchestrator/selection.py` | `orchestrator/tests/test_selection.py` |
| Change the text that a search cites | [Cleaning and deduplication](specification/search/cleaning-and-deduplication.md) | `orchestrator/markdown_cleaner.py`, `orchestrator/content_dedup.py` | `orchestrator/tests/test_markdown_cleaner.py`, `orchestrator/tests/test_content_dedup.py` |
| Change the title, dates or author of a citation | [Citation metadata](specification/search/citation-metadata.md) | `orchestrator/evidence_metadata.py` | `orchestrator/tests/test_evidence_metadata.py` |
| Change the pre-filter, the reranker or the relevance floor | [Passage selection and reranking](specification/search/passage-selection-and-reranking.md) | `orchestrator/prefilter.py`, `orchestrator/clients/reranker_client.py`, `orchestrator/evidence_quality.py` | `orchestrator/tests/test_prefilter.py`, `orchestrator/tests/test_reranker_client.py`, `orchestrator/tests/test_evidence_quality.py` |
| Change the token budget, the citations or a limit of the response | [Response assembly](specification/search/response-assembly.md) | `orchestrator/assembly.py`, `orchestrator/pipeline.py` | `orchestrator/tests/test_assembly.py`, `orchestrator/tests/test_pipeline.py` |
| Change an evidence ID or the offsets of a passage | [Evidence identity](specification/search/evidence-identity.md) | `orchestrator/clients/chunker_client.py`, `orchestrator/url_identity.py`, `semantic-chunking-service/chunking/app.py` | `orchestrator/tests/test_chunker_client.py`, `orchestrator/tests/test_url_identity.py`, `semantic-chunking-service/tests/test_app.py` |
| Change what a search does when a service fails | [Degraded modes](specification/search/degraded-modes.md) | `orchestrator/pipeline.py` | `orchestrator/tests/test_pipeline.py` |

## docs/specification/README.md

No new row: the capability list and the journey "An agent searches the live web" already link Search. The journey can link these topics instead of the capability page:

| Step | Link |
|---|---|
| 2, plan and discover | [Query planning](search/query-planning.md), [Discovery and engines](search/discovery-and-engines.md) |
| 4, select the URLs | [URL selection](search/url-selection.md) |
| 6, rerank and return | [Passage selection and reranking](search/passage-selection-and-reranking.md), [Response assembly](search/response-assembly.md) |

## docs/specification/implementation.md

No new row: every path of this capability has one.

## docs/specification/references.md

| Question | Material |
|---|---|
| Which search engines does Thorondor use, and how is one added? | [Discovery and engines](search/discovery-and-engines.md#engines) |
| What does a code in `stats.reason` mean? | [Degraded modes](search/degraded-modes.md#empty-responses) |
| How are `document_id` and `evidence_id` computed? | [Evidence identity](search/evidence-identity.md) |

## docs/adr/README.md

### Rows under the heading "Search"

- [SearXNG runs unmodified behind an HTTP interface](0100-searxng-runs-unmodified.md)
- [SearXNG serves its results as JSON](0101-searxng-serves-json.md)
- [SearXNG queries seven engines](0102-searxng-queries-seven-engines.md)
- [API-backed engines are the operator's choice](0103-api-backed-engines-are-the-operators-choice.md)
- [Search engines are reached only through SearXNG](0104-engines-are-reached-only-through-searxng.md)
- [Engine failures are not an empty result](0105-engine-failures-are-not-an-empty-result.md)
- [SearXNG requests carry a loopback client address](0106-searxng-requests-carry-a-loopback-client-address.md)
- [The SearXNG limiter passes the container address range](0107-the-searxng-limiter-passes-the-container-range.md)
- [The query planner is optional and passes the query through by default](0108-the-query-planner-is-optional.md)
- [A planner contributes at most three sub-queries](0109-a-planner-contributes-at-most-three-sub-queries.md)
- [The URL count is capped before crawling](0110-the-url-count-is-capped-before-crawling.md)
- [A missing score becomes a rank score](0111-a-missing-score-becomes-a-rank-score.md)
- [The merge keeps the best upstream score](0112-the-merge-keeps-the-best-upstream-score.md)
- [URL ranking adds a quarter of the lexical score](0113-url-ranking-adds-a-quarter-of-the-lexical-score.md)
- [Selection favors different engines and domains](0114-selection-favors-different-engines-and-domains.md)
- [A search continues with the pages it can read](0115-a-search-continues-with-the-pages-it-can-read.md)
- [trafilatura cleans pages before chunking](0116-trafilatura-cleans-pages-before-chunking.md)
- [Only pages with equal full text are duplicates](0117-only-pages-with-equal-full-text-are-duplicates.md)
- [At most 50 chunks reach the reranker](0118-at-most-50-chunks-reach-the-reranker.md)
- [The pre-filter scores words and keeps every page](0119-the-pre-filter-scores-words-and-keeps-every-page.md)
- [Relevance is judged against the original query](0120-relevance-is-judged-against-the-original-query.md)
- [Chunks without a score get a floor score](0121-chunks-without-a-score-get-a-floor-score.md)
- [Discovery and chunking failures fail the call, reranking failures do not](0122-discovery-and-chunking-fail-the-call-reranking-does-not.md)
- [A page the chunker refuses is skipped](0123-a-page-the-chunker-refuses-is-skipped.md)
- [Search does not retry a failed stage](0124-search-does-not-retry-a-failed-stage.md)
- [The response is limited by tokens](0125-the-response-is-limited-by-tokens.md)
- [The relevance floor is strict and applies only to reranked scores](0126-the-relevance-floor-is-strict.md)
- [The evidence-quality gate is off by default](0127-the-evidence-quality-gate-is-off-by-default.md)
- [Evidence, diagnostics and raw Markdown have separate limits](0128-evidence-diagnostics-and-raw-markdown-have-separate-limits.md)
- [URL diagnostics keep selected URLs first](0129-url-diagnostics-keep-selected-urls-first.md)
- [Statistics belong to one request](0130-statistics-belong-to-one-request.md)
- [An empty search is a successful response with a reason](0131-an-empty-search-is-a-successful-response-with-a-reason.md)
- [Search keeps no index and stores no page](0132-search-keeps-no-index.md)
- [A search returns evidence, not prose](0133-a-search-returns-evidence-not-prose.md)
- [A document ID hashes the final URL and the full cleaned Markdown](0134-a-document-id-hashes-the-url-and-the-full-text.md)
- [Only a verified exact slice gets an evidence ID](0135-only-a-verified-exact-slice-gets-an-evidence-id.md)
- [Citation metadata keeps its source and its conflicts](0136-citation-metadata-keeps-its-source-and-conflicts.md)
- [Raw Markdown is matched to citations by source ID](0137-raw-markdown-is-matched-by-source-id.md)
- [The pipeline alone resolves request limits](0138-the-pipeline-alone-resolves-request-limits.md)
- [Three search profiles name preset limits](0139-three-search-profiles-name-preset-limits.md)

## docs/specification/stories.md

No row: this capability has no product contract.
