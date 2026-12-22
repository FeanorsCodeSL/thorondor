# Only a verified exact slice gets an evidence ID

A URL and an excerpt do not name an exact version of a text. For text from the orchestrator the chunking service skips its pre-cleaning and returns slices with offsets, and the orchestrator compares each slice with its own text before it computes an `evidence_id` from the URL, the digest and the offsets. Text that is joined again from segments, or a position found by searching for the text, was rejected as an identity. A chunk that fails the comparison is still returned, marked as not verbatim and without an ID.

Governs [Search](../specification/search/README.md), [Evidence identity](../specification/search/evidence-identity.md), `orchestrator/clients/chunker_client.py`, `orchestrator/url_identity.py` and `semantic-chunking-service/chunking/app.py`.
