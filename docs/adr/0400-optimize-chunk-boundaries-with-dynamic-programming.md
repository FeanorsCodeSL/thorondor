# Chunk boundaries are optimized with dynamic programming

The service has to decide where one passage of a text ends and the next one begins. It computes the similarity of every pair of segments and finds, with dynamic programming, the groups of adjacent segments with the highest total similarity under a size limit. A sliding window with a similarity threshold was rejected because it decides each boundary on its own and can miss a grouping that is better overall. The authors of the algorithm report about 91% recall for it at 400 tokens and about 88% for a plain recursive splitter.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
