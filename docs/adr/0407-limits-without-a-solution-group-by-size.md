# Limits without a solution group by size

A combination of sizes can admit no split of a text, and the optimizer then has no result. The service groups the segments by size alone in that case. It is one of the three fallbacks that keep the service answering with chunks on unusual input.

Governs [Chunking](../specification/chunking/README.md), [Fallbacks](../specification/chunking/fallbacks.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
