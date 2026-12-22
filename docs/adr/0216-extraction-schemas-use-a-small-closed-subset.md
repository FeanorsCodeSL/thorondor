# Extraction schemas use a small closed subset

JSON Schema allows remote references, combinators and regular expressions, and a caller's schema becomes part of the prompt. Thorondor accepts six types and six keywords under limits of size, depth and property count, and validates with its own code. A caller therefore cannot bring in code, references, patterns or unbounded work through the schema.

Governs [Page fetch](../specification/page-fetch/README.md), [Schema extraction](../specification/page-fetch/schema-extraction.md) and `orchestrator/schema_contract.py`.
