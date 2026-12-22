# Chunking runs as a separate service

The search pipeline needs coherent passages, and so does any other consumer that indexes or summarizes text. Chunking is therefore its own HTTP service with one contract, `POST /chunk`, instead of a module of the orchestrator, so that it can be reused outside the pipeline and be tested, scaled and replaced on its own.

Governs [Chunking](../specification/chunking/README.md), [Chunk request and response](../specification/chunking/chunk-request-and-response.md) and `semantic-chunking-service`.
