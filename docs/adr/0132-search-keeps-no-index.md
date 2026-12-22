# Search keeps no index and stores no page

Thorondor is a search tool, not a knowledge base. A search reads the live web, uses the pages for one response and discards them. A persistent index or vector store was rejected: it brings the problems of storage, freshness and eviction, and a larger store of third-party content that privacy rules can apply to.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md) and `orchestrator/pipeline.py`.
