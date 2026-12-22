# Contradictory sizes are rejected

A request can replace the sizes of a strategy version. A segment size or a minimum above the maximum can leave the optimizer without a solution and give the worst chunks the service makes. `resolve_strategy` rejects both combinations with `400`, so that the fallback for limits without a solution stays reserved for unusual texts and sizes. The checks run after the replaced sizes are merged with those of the version.

Governs [Chunking](../specification/chunking/README.md), [Chunk request and response](../specification/chunking/chunk-request-and-response.md) and `semantic-chunking-service/chunking/strategies.py`.
