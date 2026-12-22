# An embedding failure returns chunks grouped by size

The embedding server is a separate dependency that can fail or answer with the wrong number of vectors. The service then groups the segments by size alone and returns `200`, because chunks without semantic boundaries are still usable. A search therefore continues, degraded but functional, when only the embedding server is down.

Governs [Chunking](../specification/chunking/README.md), [Fallbacks](../specification/chunking/fallbacks.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
