# llama.cpp servers use a context of 8192 and CLS pooling

The template `.env.llamacpp.example` sets a context of 8192 tokens for the embedding server and for the reranker, a logical and a physical batch size of 8192, and `cls` pooling for the embeddings. The logical batch size is passed to the reranker only. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Model servers](../specification/deployment/model-servers.md), `.env.llamacpp.example` and `docker-compose.llamacpp.yml`.
