# Search response
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields that `POST /v1/search`, `POST /search` and the tool `web_search` return. [Search](../search/README.md) owns how the values are produced.

## `SearchResponse`

| Field | Type | Meaning |
|---|---|---|
| `query` | string | The query of the request |
| `passages` | list of [`Passage`](#passage) | The evidence, highest score first |
| `citations` | list of [`Citation`](#citation) | The source documents of the passages |
| `stats` | [`SearchStats`](#searchstats) | Counters and diagnostics of the search |
| `raw_markdown` | list of [`RawMarkdown`](#rawmarkdown), or `null` | The Markdown of the cited pages; `null` unless the request sets `include_raw_markdown` |
| `schema_version` | always `thorondor.search.v1` | Schema version of this object |

A search without evidence is a success: `200` with empty `passages` and `citations`, and `stats.reason` set.

## `Passage`

| Field | Type | Meaning |
|---|---|---|
| `text` | string | The passage |
| `score` | number | The reranker's score. With `stats.reranked` set to `false` it is `1 / rank` in the order before reranking |
| `token_count` | integer | Tokens of the passage |
| `citation_id` | integer | The `id` of its citation |
| `start_index` | integer, 0 or more, or `null` | First character of the passage in the cleaned Markdown |
| `end_index` | integer, 1 or more, or `null` | Character after the last one of the passage |
| `verbatim` | boolean | `true` when the text is an exact slice of the cleaned Markdown; the offsets and both identifiers are then set |
| `document_id` | 64 hexadecimal characters, or `null` | Identity of the source document |
| `evidence_id` | 64 hexadecimal characters, or `null` | Identity of the exact slice; set only with `verbatim` |
| `section_heading` | string, or `null` | Heading of the section that holds the passage |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |
| `score_components` | list of up to 4 [`ScoreComponent`](#scorecomponent) | The parts of the score |

### `ScoreComponent`

| Field | Type | Meaning |
|---|---|---|
| `name` | string, up to 64 characters | Name of the part, for example `reranker` or `position_fallback` |
| `score` | number | Value of the part |
| `strategy` | string, up to 128 characters | Name and version of the rule that gave the value |

## `Citation`

| Field | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the citation, from 1 |
| `url` | string | URL of the source page |
| `title` | string | Title of the source page |
| `published` | string, or `null` | Value of `metadata.published_at` |
| `modified_at` | string, or `null` | Value of `metadata.modified_at` |
| `document_id` | 64 hexadecimal characters, or `null` | Identity of the source document |
| `evidence_spans` | list of [`EvidenceSpan`](#evidencespan) | The slices of this document that the passages use |
| `metadata` | [`CitationMetadata`](#citationmetadata), or `null` | What the page and the search result say about the document |

### `EvidenceSpan`

| Field | Type | Meaning |
|---|---|---|
| `start_index` | integer, 0 or more, or `null` | First character of the slice in the cleaned Markdown |
| `end_index` | integer, 1 or more, or `null` | Character after the last one of the slice |
| `verbatim` | boolean | `true` when the slice is exact |
| `evidence_id` | 64 hexadecimal characters, or `null` | Identity of the exact slice; set only with `verbatim` |
| `section_heading` | string, or `null` | Heading of the section that holds the slice |

### `CitationMetadata`

| Field | Type | Meaning |
|---|---|---|
| `title` | [`MetadataValue`](#metadatavalue), or `null` | Title |
| `description` | [`MetadataValue`](#metadatavalue), or `null` | Description |
| `published_at` | [`MetadataValue`](#metadatavalue), or `null` | Publication date |
| `modified_at` | [`MetadataValue`](#metadatavalue), or `null` | Modification date |
| `author` | [`MetadataValue`](#metadatavalue), or `null` | Author |
| `language` | [`MetadataValue`](#metadatavalue), or `null` | Language |
| `declared_canonical_url` | [`MetadataValue`](#metadatavalue), or `null` | Canonical URL that the page declares; advisory only |
| `conflicts` | list of up to 7 [`MetadataConflict`](#metadataconflict) | Fields for which the sources disagree |

### `MetadataValue`

| Field | Type | Meaning |
|---|---|---|
| `value` | string, up to 8192 characters | The value as text |
| `source` | `html_title`, `html_canonical`, `html_lang`, `json_ld`, `html_meta`, `page_metadata`, `discovery`, `sitemap` or `fetch_title` | Where the value was found |
| `confidence` | `high`, `medium` or `low` | Rank of that source |

### `MetadataConflict`

| Field | Type | Meaning |
|---|---|---|
| `field` | `title`, `description`, `published_at`, `modified_at`, `author`, `language` or `declared_canonical_url` | The field in conflict |
| `candidates` | list of up to 8 [`MetadataValue`](#metadatavalue) | The values found |

## `RawMarkdown`

| Field | Type | Meaning |
|---|---|---|
| `citation_id` | integer | The `id` of the citation |
| `markdown` | string | The Markdown before cleaning |
| `cleaned_markdown` | string, or `null` | The cleaned Markdown, to which the offsets refer |
| `document_id` | 64 hexadecimal characters, or `null` | Identity of the source document |

## `SearchStats`

| Field | Type | Meaning |
|---|---|---|
| `sub_queries` | list of strings | The sub-queries of the search |
| `subquery_diagnostics` | list of up to 10 [`SubqueryDiagnostic`](#subquerydiagnostic) | One entry per sub-query in the order of `sub_queries`, then one for each later [step of discovery](../search/discovery-and-engines.md#flow) that asked a source |
| `discovery_status` | `ok`, `degraded` or `unavailable` | `ok`; `degraded` when an engine or a query failed, or an answer was off topic; `unavailable` when that left no result, or when there was no source to ask. A source in `resting_engines` alone changes nothing |
| `unresponsive_engines` | list of [`UnresponsiveEngine`](#unresponsiveengine) | Engines that SearXNG reports as failed, the [browser backup](../search/browser-backup.md) `duckduckgo-browser` when it failed, and those whose answer was dropped as off topic |
| `resting_engines` | list of [`RestingEngine`](#restingengine) | Sources that are not asked for a while because they refused |
| `engine_contributions` | list of up to 32 [`EngineContribution`](#enginecontribution) | Results per engine |
| `urls_discovered` | integer | Distinct URLs after the merge |
| `urls_selected` | integer | URLs selected for reading |
| `url_diagnostics` | list of [`UrlDiagnostic`](#urldiagnostic) | One entry per URL considered, selected URLs first |
| `url_diagnostics_omitted` | list of up to 16 [`DiagnosticOmission`](#diagnosticomission) | Entries left out of `url_diagnostics`, by reason |
| `urls_crawled_ok` | integer | Selected URLs that returned content |
| `urls_crawled_failed` | integer | Selected URLs that did not |
| `fetch_outcomes` | list of up to 20 [`FetchDiagnostic`](#fetchdiagnostic) | One entry per page request |
| `fetch_outcome_counts` | list of up to 16 [`FetchOutcomeCount`](#fetchoutcomecount) | Page requests per outcome code |
| `pages_after_dedup` | integer | Pages kept after duplicates are removed |
| `pages_deduped` | integer | Duplicate pages removed |
| `pages_cleaned` | integer | Pages that the Markdown cleaner processed |
| `markdown_chars_before` | integer | Markdown characters before cleaning |
| `markdown_chars_after` | integer | Markdown characters after cleaning |
| `markdown_blocks_dropped` | integer | Markdown blocks that the cleaner dropped |
| `markdown_cleaner_version` | string, or `null` | Name and version of the cleaner |
| `pages_shortened` | integer | Pages of which only the beginning was split into chunks, because the cleaned text has more than 200,000 characters |
| `pages_unchunked` | integer | Pages without chunks: the chunking service was too slow, refused the page, or gave a malformed or empty answer |
| `chunks_produced` | integer | Chunks that the chunking service returned |
| `chunks_prefiltered` | integer | Chunks dropped before reranking |
| `chunks_sent_to_reranker` | integer | Chunks kept for reranking |
| `prefilter_strategy` | string, or `null` | Name and version of the prefilter |
| `reranker_batches` | integer | Requests sent to the reranker |
| `reranker_batches_failed` | integer | Reranker requests that failed |
| `reranker_floor_filled` | boolean | `true` when chunks without a score took a score below the lowest one |
| `chunks_reranked` | integer | Chunks that the reranker scored |
| `passages_dropped_below_threshold` | integer | Chunks dropped by the relevance threshold |
| `relevance_threshold_policy` | string, or `null` | The threshold applied; `null` when none applies |
| `evidence_quality_strategy` | string, or `null` | Name and version of the quality filter; `null` when it did not run |
| `evidence_quality_chunks_dropped` | integer | Chunks that the quality filter dropped |
| `evidence_quality_drops` | list of up to 8 [`EvidenceQualityDrop`](#evidencequalitydrop) | Those chunks, by rule |
| `evidence_items_omitted` | integer | Chunks left out by the evidence byte limits |
| `evidence_bytes_omitted` | integer | Bytes of those chunks |
| `raw_markdown_omitted` | integer | Pages left out of `raw_markdown` by its limits |
| `chunk_strategy` | string, or `null` | Chunking strategy of the first chunk |
| `embedding_degraded` | boolean | `true` when a chunk was made without embeddings |
| `reranked` | boolean | `true` when the reranker ordered the passages |
| `tokens_returned` | integer | Tokens of all passages |
| `elapsed_ms` | integer | Duration of the search |
| `reason` | [search reason](outcome-codes.md#search-reasons), or `null` | Why there are no passages; `null` when there are |

### `SubqueryDiagnostic`

| Field | Type | Meaning |
|---|---|---|
| `query` | string, up to 500 characters | The query sent. A later step sends the query of the request, so the same text can have two entries |
| `status` | `ok` or `failed` | Whether a source was asked and an answer arrived |
| `elapsed_ms` | integer, 0 or more | Duration, with the wait for a free source |
| `result_count` | integer, 0 or more | Results returned, without the dropped off-topic ones |
| `failure_reason` | `timeout`, `transport_error`, `upstream_status_error`, `malformed_response`, `unavailable` or `search_provider_unavailable`, or `null` | Why the query failed. `search_provider_unavailable`: no source was free in time, or SearXNG lists none. A search whose SearXNG sources all rest has such an entry also when the browser backup then answers |

### `UnresponsiveEngine`

| Field | Type | Meaning |
|---|---|---|
| `engine` | string | Engine |
| `reason` | string | Reason that SearXNG gives, a [reason of the browser backup](../search/browser-backup.md#failures) such as `challenge`, or `off_topic` |

### `RestingEngine`

| Field | Type | Meaning |
|---|---|---|
| `engine` | string | Source. A refusal of `duckduckgo-browser` rests `duckduckgo` too |
| `rest_ends_at` | string, a UTC date and time in ISO 8601 | When the source can be asked again |

### `EngineContribution`

| Field | Type | Meaning |
|---|---|---|
| `engine` | string, up to 128 characters | Engine |
| `contribution_count` | integer, 1 or more | Results that name the engine |

### `UrlDiagnostic`

| Field | Type | Meaning |
|---|---|---|
| `url` | string | URL of the result |
| `title` | string | Title of the result |
| `engine` | string | Engine of the best result for this URL |
| `engines` | list of up to 16 strings | Every engine that returned it |
| `positions` | list of up to 16 integers | Positions at which it was returned |
| `contributing_subqueries` | list of up to 8 strings | Queries that returned it |
| `contribution_count` | integer, 1 or more | Results merged into this entry |
| `independent_subquery_count` | integer, 0 or more | Distinct queries that returned it |
| `best_upstream_score` | number, or `null` | Best score from SearXNG, or `1 / position` for a result of the browser backup |
| `discovery_score` | number | Same value as `best_upstream_score` |
| `lexical_selection_score` | number | Share of the query's words found in title, snippet and URL |
| `selected` | boolean | Whether the URL was read |
| `selection_reason` | string, or `null` | Rule that selected it |
| `filtered_reason` | string, or `null` | Rule that left it out |

### `DiagnosticOmission`

| Field | Type | Meaning |
|---|---|---|
| `reason` | string, up to 64 characters | Reason |
| `count` | integer, 1 or more | Entries |

### `EvidenceQualityDrop`

| Field | Type | Meaning |
|---|---|---|
| `reason` | string, up to 64 characters | Rule |
| `count` | integer, 1 or more | Chunks |

### `FetchDiagnostic`

| Field | Type | Meaning |
|---|---|---|
| `requested_url` | string | URL requested |
| `final_url` | string, or `null` | URL after redirects |
| `outcome` | [fetch outcome code](outcome-codes.md#fetch-outcome-codes) | Outcome of the request |
| `retryable` | boolean | Whether a later attempt can succeed |
| `status_code` | integer, 100 to 599, or `null` | HTTP status of the page |
| `content_type` | string, or `null` | Media type of the page |
| `title` | string, or `null` | Title of the page |
| `retrieval_method` | string, or `null` | How the page was read |
| `elapsed_ms` | integer, 0 or more | Duration |

### `FetchOutcomeCount`

| Field | Type | Meaning |
|---|---|---|
| `outcome` | [fetch outcome code](outcome-codes.md#fetch-outcome-codes) | Outcome |
| `count` | integer, 1 or more | Pages with that outcome |

## Limits

The constants are in `orchestrator/models.py`; what does not fit is counted in `stats`.

| Part | Most items | Most bytes |
|---|---|---|
| Evidence before the token budget applies | 50 | 262144 in total, 65536 per item; a longer item is shortened |
| `raw_markdown` | 20 | 524288 in total, 262144 per item |
| `stats.url_diagnostics` | 50 | 65536 in total |
