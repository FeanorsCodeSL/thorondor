# Every response names the path that made its chunks

Chunks grouped by size after an embedding failure looked the same as semantic chunks, so nobody could tell a full result from a degraded one, and quality fell without a signal. The response and the metadata of every chunk therefore carry `chunk_strategy`, which names the path, and `embedding_degraded`, which says that the embedding request failed.

Governs [Chunking](../specification/chunking/README.md), [Fallbacks](../specification/chunking/fallbacks.md), `semantic-chunking-service/chunking/app.py` and `semantic-chunking-service/chunking/base.py`.
