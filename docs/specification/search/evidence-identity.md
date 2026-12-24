# Evidence identity
[Search](README.md) · [System specification](../README.md)

How a passage identifies the exact text it quotes, and which parts of the system make that exact. Read this page before you change text between cleaning and the response, an ID, or the offsets produced by chunking.

## Rule

A **verbatim** passage is a slice of the cleaned Markdown of one page: `cleaned_markdown[start_index:end_index]` equals `text`, character by character. The offsets count Unicode code points, start at 0, and exclude the end. Only a verbatim passage has an `evidence_id`.

| ID | Computed from | Equal when |
|---|---|---|
| `document_id` | SHA-256 of the final URL without its fragment, a zero byte, and the SHA-256 digest of the cleaned Markdown | The same final URL gave the same cleaned Markdown |
| `evidence_id` | SHA-256 of the same URL, a zero byte, the same digest, a zero byte, and `start:end` in ASCII | It is the same slice of the same document |

- Text is encoded as UTF-8. Nothing normalizes it before hashing: a different line ending or space gives a different ID.
- The order of results, the engines, the reranker and the fetch time are not inputs, so they change no ID.
- `document_id_for`, `cleaned_markdown_sha256` and `evidence_id_for` in `orchestrator/url_identity.py` compute the values. [URL safety](../url-safety/README.md) owns that file and the rules for URLs.

## Flow

1. [Cleaning](cleaning-and-deduplication.md) fixes the Markdown of the page. `InProcessSemanticChunker._chunk_page` in `orchestrator/chunking/service.py` computes `document_id` and the digest from the full cleaned Markdown.
2. `InProcessSemanticChunker` passes the text, [shortened](cleaning-and-deduplication.md#flow) when it exceeds 200,000 characters, to `ClusterSemanticChunker.split_text_with_metadata(..., preserve_offsets=True)`. The chunker returns exact slices with `start_index`, `end_index` and `verbatim` `true`, or marks chunks `verbatim` `false` if its own contiguity check fails ([Chunking](../chunking/README.md)).
3. `_exact_span` in `orchestrator/chunking/service.py` trusts no offset without a check: `verbatim` must be `true`, the offsets must be integers inside `page.markdown`, and `page.markdown[start_index:end_index]` must equal the chunk's text.
4. A chunk that passes gets its `evidence_id` and the nearest heading above it as `section_heading`. Headings inside fenced code do not count, and a heading is cut at 512 bytes.
5. A chunk that fails keeps its text and `document_id`, has `verbatim` `false`, and has no offsets and no `evidence_id`.
6. When [response assembly](response-assembly.md) shortens a verbatim passage, it recomputes `end_index` and `evidence_id` for the shorter slice.
7. `Passage` and `EvidenceSpan` in `orchestrator/models.py` refuse a verbatim item without offsets or ID, and an ID on an item that is not verbatim.

## Checking a passage

Request `include_raw_markdown`. For the passage's citation, `cleaned_markdown` is the text the offsets refer to, and slicing it by code points gives `text`. In a language whose strings count UTF-16 units, convert the offsets first.

## Limits

- An ID identifies a text at a URL. It does not say that the page still shows the text or that the text is true.
- A new trafilatura version or option can change the cleaned Markdown, and with it every ID of the page.
- The final URL of a page read at its [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses) is the discovered URL, so two addresses of one question, such as `/q/<id>` and `/questions/<id>/<slug>`, give two IDs. The same page read at its normal address has another text and another ID, and a changed score of an answer changes the text too.
- A search stores nothing, so the service cannot resolve an ID back to its text.

## Decision

- [A document ID hashes the final URL and the full cleaned Markdown](../../adr/0134-a-document-id-hashes-the-url-and-the-full-text.md)
- [Only a verified exact slice gets an evidence ID](../../adr/0135-only-a-verified-exact-slice-gets-an-evidence-id.md)
