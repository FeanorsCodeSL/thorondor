# The embedding client opens one HTTP client per batch

`EmbeddingFunction` opens an `httpx.Client` for each batch and closes it after the answer, so every batch pays for a new connection. The clients of the orchestrator each reuse one client instead. The reason for this choice was not recorded.

Governs [Chunking](../specification/chunking/README.md), [Embedding requests](../specification/chunking/embedding-requests.md) and `semantic-chunking-service/chunking/embedding_function.py`.
