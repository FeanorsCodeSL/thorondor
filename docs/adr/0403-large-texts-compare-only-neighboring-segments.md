# A large text compares only neighboring segments

The similarity matrix of the optimizer grows with the square of the number of segments and can exhaust the memory of the container. Above `CHUNKER_MAX_SEGMENTS_DP` segments the service compares each segment only with the next one, which needs memory in proportion to the number of segments. The groups are slightly worse than those of the optimizer, and they still follow the meaning of the text. The count is checked before the matrix is allocated, and a test keeps that order.

Governs [Chunking](../specification/chunking/README.md), [Fallbacks](../specification/chunking/fallbacks.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
