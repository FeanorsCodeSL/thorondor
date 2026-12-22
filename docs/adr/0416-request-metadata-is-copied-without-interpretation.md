# Request metadata is copied without interpretation

The callers of the service chunk different things: a crawled web page has a URL and a title, and a local document has an ID and a file name. `metadata` is an open object that the service copies to every chunk and never reads, so that one contract serves both without the service knowing the difference.

Governs [Chunking](../specification/chunking/README.md), [Chunk request and response](../specification/chunking/chunk-request-and-response.md) and `semantic-chunking-service/chunking/app.py`.
