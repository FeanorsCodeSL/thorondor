# Ticket 02: glossary terms

The headings below are `###` groups under `## Language` in `GLOSSARY.md`.

## Search

**Sub-query**:
One query that the planner forms from the caller's query and that discovery sends to SearXNG as one request.
_Avoid_: search term (a word of the query), expanded query

**Discovery**:
Turning sub-queries into candidate URLs through SearXNG, before any page is read.
_Avoid_: search (the whole path from a query to passages), crawl (reading the pages of one site)

**Engine**:
One public search provider that SearXNG queries.
_Avoid_: backend (SearXNG itself), provider (a server that runs a model)

**Unresponsive engine**:
An engine that SearXNG reports as failed or suspended inside an answer that otherwise succeeds.
_Avoid_: dead engine, missing engine

**Contribution**:
One engine's report of one URL for one sub-query.
_Avoid_: hit, vote (contributions do not change the ranking)

**Discovery status**:
Whether discovery worked: `ok`, `degraded` when an engine or a sub-query failed and results remain, or `unavailable` when none remain.
_Avoid_: health (the state of the process, independent of a search)

**Search profile**:
A named set of limits for a search: `quick`, `research` or `deep`.
_Avoid_: profile alone (it also names a kind of structured extraction)

**Token budget**:
The most tokens the passages of one response may hold, where a token is a word separated by whitespace.
_Avoid_: context window (the limit of a language model), max tokens

**URL diagnostic**:
The record of why a search selected or left out one discovered URL.
_Avoid_: fetch outcome (what happened when the page was read)

**Pre-filter**:
The step that limits the chunks sent to the reranker by comparing words.
_Avoid_: selection (it chooses URLs), relevance floor (it uses the reranker's scores)

**Relevance floor**:
The score a reranked chunk must exceed to stay in the answer.
_Avoid_: threshold, floor score (a score given to a chunk that has none)

**Floor score**:
The score below every received one that a chunk gets when the reranker did not score it.
_Avoid_: relevance floor (the limit that drops chunks), zero score

**Position fallback**:
The order of the chunks before reranking, used as the ranking when the reranker is down.
_Avoid_: default ranking

**Evidence-quality gate**:
The optional step that drops chunks made of menus, footers or generic links.
_Avoid_: quality score (the gate gives none), cleaning (it works on the whole page)

## Evidence

**Passage**:
A piece of page text that a search returns, with its score and its citation.
_Avoid_: snippet (the short text a search engine shows), chunk (a piece of text before it is chosen), answer

**Citation**:
The source of one or more passages: the page's URL, title, metadata and document ID.
_Avoid_: reference, link

**Cleaned Markdown**:
The text of a page after menus and other repeated parts are removed; passages quote it.
_Avoid_: raw Markdown (the text before cleaning), page content

**Verbatim**:
Said of a passage that equals, character by character, the slice of cleaned Markdown its offsets name.
_Avoid_: exact match (a search method), quoted

**Evidence span**:
The start and end of a passage in the cleaned Markdown, counted in Unicode code points, with the end excluded.
_Avoid_: range, byte offsets

**Document ID**:
The identifier of one text at one final URL; it changes when either changes.
_Avoid_: page ID, `source_id` (a number inside one search)

**Evidence ID**:
The identifier of one exact slice of one document.
_Avoid_: citation ID (a number inside one response)
