# The minimum chunk size is a soft limit

The last chunk holds what is left of the text, which can be less than the minimum. The optimizer accepts a last chunk below `min_chunk_tokens`, and a text shorter than the minimum becomes one small chunk, as in the published form of the algorithm. Merging a small last chunk into the one before it was left out, because it would move chunk boundaries and need a new strategy version.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
