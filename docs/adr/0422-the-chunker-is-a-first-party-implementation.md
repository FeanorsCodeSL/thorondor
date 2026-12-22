# The chunker is a first-party implementation of a published algorithm

The algorithm comes from a publication of Chroma Research, and the separator list of the splitter is inspired by LangChain. The service implements both in its own code, copies no source of either project, and credits them in the code and in [THIRD-PARTY-NOTICES.md](../../THIRD-PARTY-NOTICES.md). Using a published algorithm carries no license obligation, and the credit shows users where it comes from.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md), `semantic-chunking-service/chunking/cluster_semantic.py` and `semantic-chunking-service/chunking/recursive_splitter.py`.
