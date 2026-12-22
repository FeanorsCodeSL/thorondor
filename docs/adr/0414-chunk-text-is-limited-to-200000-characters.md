# The text of a chunk request is limited to 200,000 characters

The work and the memory of a request grow with its text, and the text had no upper limit. `ChunkRequest` accepts at most 200,000 characters and rejects a longer text with `422` before any work starts. The source that introduced the limit does not say why it is this number.

Governs [Chunking](../specification/chunking/README.md), [Chunk request and response](../specification/chunking/chunk-request-and-response.md) and `semantic-chunking-service/chunking/models.py`.
