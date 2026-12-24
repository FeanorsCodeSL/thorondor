# Offsets and exact mode
[Chunking](README.md) · [System specification](../README.md)

How in-process chunking preserves exact source slices, what `start_index`, `end_index` and `verbatim` mean, and how texts over 200,000 characters are shortened. Read it before you change `orchestrator/chunking/service.py`, `orchestrator/chunking/cluster_semantic.py` or a caller that slices text by offsets.

## Exact mode

`InProcessSemanticChunker` always calls `ClusterSemanticChunker.split_text_with_metadata(..., preserve_offsets=True)` on the cleaned Markdown of each page without altering the text.

Offsets count Unicode code points, start at 0, and exclude `end_index`.

1. `RecursiveCharacterTextSplitter.split_text_with_spans` cuts the text into segments and verifies that they are contiguous and cover the whole text.
2. A chunk starts where its first segment starts and ends where its last segment ends. Its `text` is `text[start_index:end_index]`, line breaks included, and its `token_count` is `count_tokens(text[start_index:end_index])`.
3. A chunk that holds only whitespace is omitted.
4. When the span check in step 1 fails, `ClusterSemanticChunker` falls back to approximate offsets and marks every chunk `verbatim=False`.
5. `InProcessSemanticChunker._exact_span` verifies `verbatim is True`, integer bounds within `page.markdown`, and `page.markdown[start_index:end_index] == result.text` before computing `evidence_id` and `section_heading`.

[Every grouping path](fallbacks.md) keeps exact slices, including after an embedding failure or above `CHUNKER_MAX_SEGMENTS_DP`. [Evidence identity](../search/evidence-identity.md) owns `document_id` and `evidence_id`.

## Length shortening

Pages longer than 200,000 characters (`MAX_CHUNK_TEXT_CHARS` in `orchestrator/chunking/service.py`) are shortened to a prefix before segmentation and counted in `stats.pages_shortened`:

1. Cut at the last paragraph break in the second half of the 200,000-character prefix.
2. Without one, cut at the last whitespace character within the prefix.
3. Without whitespace, cut at 200,000 characters.

Because the shortened text is an unmodified prefix of `page.markdown`, every chunk offset remains an exact offset into the full cleaned Markdown, and `document_id` hashes the full cleaned Markdown.

## Approximate mode

Callers that invoke `ClusterSemanticChunker.split_text_with_metadata` directly with `preserve_offsets=False` (such as non-verbatim parity fixtures) join trimmed segments with a single space and compute approximate offsets with `_calculate_segment_positions`. Such chunks have `verbatim=False` and receive no `evidence_id` if passed through `InProcessSemanticChunker`.

## Limits

- Do not slice `cleaned_markdown` by offsets when `verbatim` is `false`.

## Decision

- [Only a verified exact slice gets an evidence ID](../../adr/0135-only-a-verified-exact-slice-gets-an-evidence-id.md)
- [A search keeps the pages it split in time](../../adr/0140-a-search-keeps-the-pages-it-split-in-time.md)
- [Chunking runs in-process asynchronously with bounded DP memory](../../adr/0425-chunking-runs-in-process-asynchronously.md)
