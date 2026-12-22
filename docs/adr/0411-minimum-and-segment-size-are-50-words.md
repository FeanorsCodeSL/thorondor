# The minimum chunk size and the segment size are 50 words

`cluster-semantic@1` cuts a text into segments of at most 50 tokens and asks the optimizer for chunks of at least 50 tokens. The reason for this choice was not recorded.

Governs [Chunking](../specification/chunking/README.md), [Strategy versions and golden files](../specification/chunking/strategy-versions-and-golden-files.md) and `semantic-chunking-service/chunking/strategies.py`.
