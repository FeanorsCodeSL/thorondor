# A missing score becomes a rank score

SearXNG can return results with a score of zero or without one. When every score was zero, selection fell back to the alphabetical order of the URLs and spent its places on whichever came first. The client therefore replaces a missing, zero or negative score with `1 / position`, so SearXNG's own order decides.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md) and `orchestrator/clients/searxng_client.py`.
