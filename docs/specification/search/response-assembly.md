# Response assembly
[Search](README.md) · [System specification](../README.md)

How ranked chunks become passages, citations and optional raw Markdown within the limits of a request. Read this page before you change a limit, the token budget, citation numbering or what a search returns or keeps.

A search returns evidence: passages quoted from pages, each with its citation. It writes no answer or summary. [Agent interface](../agent-interface/README.md) lists the fields, their types and the status codes.

## Limits of a request

`_request_limits` in `orchestrator/pipeline.py` is the only place that resolves them, for REST and MCP alike:

| Limit | Taken from, first that has a value |
|---|---|
| `token_budget` | The request, the search profile, `DEFAULT_TOKEN_BUDGET` |
| `max_urls` | The request, the search profile, `MAX_URLS`; then at most `MAX_INTERNAL_FANOUT` |
| `max_passages` | The request, the search profile; otherwise no limit of its own |

The profiles are `quick`, `research` and `deep`. The variables `SEARCH_PROFILE_<NAME>_TOKEN_BUDGET`, `SEARCH_PROFILE_<NAME>_MAX_URLS` and `SEARCH_PROFILE_<NAME>_MAX_PASSAGES` set them; [Deployment](../deployment/README.md) owns the values. A request without `search_profile` uses no profile.

## Flow

1. `_bound_evidence` orders the chunks by score, then source URL, then position. It keeps at most 50 chunks and 262,144 bytes of JSON. A chunk over 65,536 bytes is shortened to fit. `stats.evidence_items_omitted` and `stats.evidence_bytes_omitted` count what is left out.
2. `ResultAssemblerImpl` in `orchestrator/assembly.py` takes chunks by score until `max_passages` is reached, and adds each one that fits the rest of `token_budget`.
3. A chunk that does not fit is shortened to the remaining tokens at the end of a token span from `iter_token_spans` (`orchestrator/text_tokens.py`). When the number of spans does not match `chunk.token_count`, the chunk is skipped instead. `truncate_to_char_count` uses `count_tokens` from the same module so character-bounded trims align across Latin, non-Latin and CJK text.
4. Each passage points to a citation. Passages of the same `document_id` share one citation, whose `url` is the final URL of the page. For a page read at its [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses), that is the normal address. Citations are numbered from 1 in the order of first use. `evidence_spans` of a citation lists the spans of its passages.
5. `stats.tokens_returned` is the sum of the passages' tokens.

A shortened passage keeps its [evidence identity](evidence-identity.md): its span and ID are computed again.

## Raw Markdown

With `include_raw_markdown`, the response has one item per citation: `markdown` is what Crawl4AI returned, or the text built from the answer of a [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses), and `cleaned_markdown` is the text the evidence offsets refer to. Pages without a citation are not returned. The list has at most 20 items, 262,144 bytes per item and 524,288 bytes in total; an item over a limit is left out whole and counted in `stats.raw_markdown_omitted`.

Evidence, URL diagnostics and raw Markdown have separate limits, so a long list of one does not shorten another.

## Empty responses

A search that finds nothing usable is a successful response with no passages and a code in `stats.reason`. [Degraded modes](degraded-modes.md#empty-responses) lists the codes. When no chunk fits the token budget, `passages` is empty and `stats.reason` is `null`.

## What is kept

- A search stores no page, passage or query. No web index or vector store exists. Every search reads the live web.
- Discovery keeps the pauses, rests and request counts of its sources in the [discovery state](discovery-and-engines.md#state), which holds no query and no result.
- `stats` belongs to one request. Searches that run at the same time do not share counters.
- The log events `search_completed` and `discovery_request` report counters, source names and a hash of the query. [Agent interface](../agent-interface/README.md) owns logging, including what other log lines hold.

## Limits

- A token is counted by `count_tokens` in `orchestrator/text_tokens.py` (each CJK, Kana or Hangul code point and each contiguous non-whitespace non-CJK run counts as one token), matching `cluster-semantic@2` in [Chunking](../chunking/README.md). The count is not that of a language model.
- `SEARCH_ROUTE_DEADLINE_S` limits the whole search, and the process admits a limited number of searches at a time. [Agent interface](../agent-interface/README.md) owns both and their errors.
- Text, titles and metadata come from web pages. They are untrusted data, and every passage says so in `provenance` and `trust`.

## Decision

- [The response is limited by tokens](../../adr/0125-the-response-is-limited-by-tokens.md)
- [Evidence, diagnostics and raw Markdown have separate limits](../../adr/0128-evidence-diagnostics-and-raw-markdown-have-separate-limits.md)
- [Statistics belong to one request](../../adr/0130-statistics-belong-to-one-request.md)
- [Search keeps no index and stores no page](../../adr/0132-search-keeps-no-index.md)
- [A search returns evidence, not prose](../../adr/0133-a-search-returns-evidence-not-prose.md)
- [Raw Markdown is matched to citations by source ID](../../adr/0137-raw-markdown-is-matched-by-source-id.md)
- [The pipeline alone resolves request limits](../../adr/0138-the-pipeline-alone-resolves-request-limits.md)
- [Three search profiles name preset limits](../../adr/0139-three-search-profiles-name-preset-limits.md)
- [Tokens count Unicode words and CJK characters](../../adr/0426-tokens-count-unicode-words-and-cjk-characters.md)
