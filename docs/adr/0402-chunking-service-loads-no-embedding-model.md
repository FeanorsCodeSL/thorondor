# Chunking loads no embedding model

Semantic grouping needs one vector per segment. The in-process chunker loads no model and calls the server that `EMBEDDING_ENDPOINT` names through the OpenAI `/v1/embeddings` contract, whatever software answers it. This keeps the orchestrator light, stateless and free of GPU dependencies, and lets Thorondor share one embedding model with other consumers so that their vectors stay comparable.

Governs [Chunking](../specification/chunking/README.md), [Embedding requests](../specification/chunking/embedding-requests.md) and `orchestrator/chunking/embedding_client.py`.
