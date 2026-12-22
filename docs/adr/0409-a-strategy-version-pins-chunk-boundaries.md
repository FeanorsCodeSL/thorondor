# A strategy version pins chunk boundaries

A consumer that stores chunks must be able to tell that the chunking has changed and to chunk its texts again on purpose, instead of mixing incompatible chunks. Every request resolves to a named strategy version, which the response and every chunk carry. Golden files with stub vectors and a test of the registered sizes fail when a boundary moves, because without them an edit of a size or of the algorithm would change the boundaries of the same version unnoticed. A change of the boundaries normally becomes a new version.

Governs [Chunking](../specification/chunking/README.md), [Strategy versions and golden files](../specification/chunking/strategy-versions-and-golden-files.md), `semantic-chunking-service/chunking/strategies.py`, `semantic-chunking-service/tests/golden` and `scripts/gen_cluster_semantic_golden.py`.
