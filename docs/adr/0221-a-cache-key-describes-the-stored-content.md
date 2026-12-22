# A cache key describes the stored content

The same URL gives different results for different capabilities or cleaner versions. The key therefore holds a conservative form of the URL, the capabilities, the retrieval variant and the cleaner version, and a request whose output the key does not describe bypasses the cache, as does a URL with credentials. `www` and the bare domain stay separate, because one aggressive normalizer must not serve display, deduplication and caching. Chunker and embedding versions are left out, because the cache stores the page before it is split.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/page_cache.py`.
