# Only a verified exact slice gets an evidence ID

A URL and an excerpt do not name an exact version of a text. The in-process chunker splits the cleaned Markdown with exact offsets and `InProcessSemanticChunker` compares each emitted slice with the page's cleaned Markdown before computing an `evidence_id` from the URL, the digest and the offsets. Text that is joined again from segments, or a position found by searching for the text, was rejected as an identity. A chunk that fails the comparison is still returned, marked as not verbatim and without offsets or an ID.

Governs [Search](../specification/search/README.md), [Evidence identity](../specification/search/evidence-identity.md), `orchestrator/chunking/service.py`, `orchestrator/chunking/cluster_semantic.py` and `orchestrator/url_identity.py`.
