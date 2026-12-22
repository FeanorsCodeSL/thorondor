# Vectors and matrix are released before the chunks are built

The vectors and the similarity matrix of a long text are large. `split_text_with_metadata` deletes both and runs the garbage collector as soon as the optimizer has finished, before it builds the chunks, so that their memory is not held longer than the optimizer needs it.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
