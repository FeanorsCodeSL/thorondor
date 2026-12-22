# A large text breaks below the 25th percentile of similarity

The neighbor comparison for large texts needs a threshold that says when two neighbors belong to different chunks. It uses the 25th percentile of all neighbor similarities of the text, so the threshold follows the text, and it applies only once the chunk holds `min_chunk_tokens`. The reason for this choice was not recorded.

Governs [Chunking](../specification/chunking/README.md), [Fallbacks](../specification/chunking/fallbacks.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
