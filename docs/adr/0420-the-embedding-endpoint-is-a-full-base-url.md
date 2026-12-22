# The embedding endpoint is a full base URL

`EMBEDDING_ENDPOINT` can name a managed server behind TLS, a path prefix or an implicit port. The service keeps the scheme, host, port and path of the value and appends only the missing part of `/v1/embeddings`. Rebuilding the URL from host and port was rejected, because it forced `http`, required an explicit port and dropped the path, so such a server could not be configured.

Governs [Chunking](../specification/chunking/README.md), [Embedding requests](../specification/chunking/embedding-requests.md) and `semantic-chunking-service/chunking/embedding_function.py`.
