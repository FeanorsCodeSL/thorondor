# The reward cache lives for one run

The optimizer keeps the reward of each group of segments in a cache whose size `REWARD_CACHE_MAX_SIZE` bounds. The cache is created for each run and discarded with it, because a reward depends on the similarity matrix of that run. A cache per instance or per module was rejected, because it would mix the rewards of different texts.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `semantic-chunking-service/chunking/cluster_semantic.py`.
