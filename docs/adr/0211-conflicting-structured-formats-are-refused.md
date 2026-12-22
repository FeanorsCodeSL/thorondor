# Conflicting structured formats are refused

A request may name several structured formats. The formats are a closed list, each named format has its own result entry, and a repeated format or a format without the capability it needs is refused with the request. Accepting them was rejected, because one result could then overwrite another.

Governs [Page fetch](../specification/page-fetch/README.md), [Structured formats](../specification/page-fetch/structured-formats.md), `orchestrator/models.py` and `orchestrator/fetch_pipeline.py`.
