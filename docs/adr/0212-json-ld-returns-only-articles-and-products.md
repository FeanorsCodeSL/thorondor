# JSON-LD returns only articles and products

Pages declare many types of JSON-LD. The `json_ld` format returns only articles and products, each with a fixed list of fields, and skips every other type and every node that claims to be both. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Structured formats](../specification/page-fetch/structured-formats.md) and `orchestrator/structured_extraction.py`.
