# Offsets and exact mode
[Chunking](README.md) · [System specification](../README.md)

How `source_type` prepares the text, and what `start_index`, `end_index` and `verbatim` of a chunk mean. Read it before you change `semantic-chunking-service/chunking/textprep.py`, the building of a chunk, or a caller that cuts the text by offsets.

## Source types

| `source_type` | Preparation | Offsets | `verbatim` |
|---|---|---|---|
| `DOCUMENT` | Whitespace at both ends is removed | Approximate, into the prepared text | `false` |
| `WEB_MARKDOWN` | Lines that hold only a Markdown image are removed, three or more consecutive line breaks become two, and whitespace at both ends is removed | Approximate, into the prepared text | `false` |
| `ORCHESTRATOR_MARKDOWN` | None | Exact, into `text` | `true` |

`preclean` in `semantic-chunking-service/chunking/textprep.py` makes the preparation. A new source type gets its rules there.

Offsets count Unicode code points, and `end_index` is exclusive.

## Exact mode

`ORCHESTRATOR_MARKDOWN` is the exact mode, for Markdown that is already clean. The orchestrator sends it for every page of a [search](../search/README.md).

1. `split_text_with_spans` cuts the text into segments and checks that they are contiguous and cover the whole text.
2. A chunk starts where its first segment starts and ends where its last segment ends. Its `text` is `text[start_index:end_index]` of the request, line breaks included, and its `token_count` is counted on that slice.
3. A chunk that would hold only whitespace is left out.
4. When the check of step 1 fails, the text is chunked with approximate offsets and every chunk has `verbatim` `false`.

[Every grouping path](fallbacks.md) keeps the exact slices, also after an embedding failure. The service proves only that a chunk is a slice of the request; [Search](../search/README.md) owns evidence identity and what the orchestrator verifies before it issues an ID.

## Approximate offsets

For the other source types a chunk is its segments without surrounding whitespace, joined by one space, so the line breaks between segments are lost. `_calculate_segment_positions` finds each segment by searching the prepared text from the end of the one before it.

## Limits

- Do not cut the text by offsets when `verbatim` is `false`.
- The offsets of `DOCUMENT` and `WEB_MARKDOWN` do not refer to the text of the request when the preparation removed something.

## Decision

- [The source type selects the text preparation](../../adr/0415-the-source-type-selects-the-text-preparation.md)
- [Search](../search/README.md) records the decision on evidence identity and exact slices.
