# Structured values point to their source

Links, tables and JSON-LD are read from HTML that a caller does not trust. The parser is deterministic, and each value carries the identity of the document and the exact range of its HTML element. A caller can then check that a value comes from the page that was fetched, and a challenge or failed page cannot be cited, because it has no document identity.

Governs [Page fetch](../specification/page-fetch/README.md), [Structured formats](../specification/page-fetch/structured-formats.md) and `orchestrator/structured_extraction.py`.
