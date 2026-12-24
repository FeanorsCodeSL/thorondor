# The reward cache lives for one run

The optimizer accumulates segment-group reward sums incrementally in a per-run array discarded when the run ends, because every reward belongs to the similarity matrix of that run. Keeping a cross-run cache per instance or per module was rejected because it would mix the rewards of different texts, and recomputing full submatrix sums inside a per-run LRU cache was replaced by incremental per-run accumulation to keep large spaceless documents fast without extra matrix memory (`REWARD_CACHE_MAX_SIZE` remains validated as an explicit configuration key).

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `orchestrator/chunking/cluster_semantic.py`.
