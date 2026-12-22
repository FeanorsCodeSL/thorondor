# Embedding requests use batches of 64 texts and a timeout of 60 seconds

The chunking service sends the segments of a text to the embedding server in batches. The environment template sets `EMBEDDING_BATCH_SIZE` to `64` and `EMBEDDING_TIMEOUT_S` to `60`. The first design of the service had the same two values as defaults in its code. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Configuration](../specification/deployment/configuration.md), [Chunking](../specification/chunking/README.md), [Embedding requests](../specification/chunking/embedding-requests.md), `.env.example` and `thorondor_cli/templates/env.example`.
