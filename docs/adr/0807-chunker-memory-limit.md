# The chunking service has a memory limit

The chunking service builds a similarity matrix of 32-bit floats with one row and one column per segment, up to `CHUNKER_MAX_SEGMENTS_DP` segments. At the default of 10,000 segments the matrix needs about 400 MB. The Compose files therefore give the container the memory limit `CHUNKER_MEM_LIMIT`, sized to that peak. No source explains the exact value `768m`.

Governs [Deployment](../specification/deployment/README.md), [Compose stacks](../specification/deployment/compose-stacks.md), [Chunking](../specification/chunking/README.md), `docker-compose.yml` and `docker-compose.production.yml`.
