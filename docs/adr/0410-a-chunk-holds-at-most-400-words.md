# A chunk holds at most 400 words

The size limit of a chunk trades recall against precision. `cluster-semantic@1` limits a chunk to 400 tokens, because the authors of the algorithm recommend 400 for the best recall; the alternative they give is 200, for the best precision.

Governs [Chunking](../specification/chunking/README.md), [Strategy versions and golden files](../specification/chunking/strategy-versions-and-golden-files.md) and `semantic-chunking-service/chunking/strategies.py`.
