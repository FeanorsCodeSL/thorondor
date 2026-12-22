# The chunking service loads no embedding model

Semantic grouping needs one vector per segment. The service loads no model and calls the server that `EMBEDDING_ENDPOINT` names through the OpenAI `/v1/embeddings` contract, whatever software answers it. This keeps the service light, CPU-bound, stateless and horizontally scalable, and it lets the service share one embedding model with other consumers, so that their vectors stay comparable.

Governs [Chunking](../specification/chunking/README.md), [Embedding requests](../specification/chunking/embedding-requests.md) and `semantic-chunking-service/chunking/embedding_function.py`.
