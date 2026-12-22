# The chunk handler is synchronous

Chunking blocks on embedding requests and on computation. The handler of `POST /chunk` is a plain `def`, so FastAPI runs it in its thread pool and the event loop is not blocked. The embedding client is shared by all threads of the process and must hold no state of a request, so the request path registers no progress callback on it.

Governs [Chunking](../specification/chunking/README.md), [Chunk request and response](../specification/chunking/chunk-request-and-response.md), `semantic-chunking-service/chunking/app.py` and `semantic-chunking-service/chunking/embedding_function.py`.
