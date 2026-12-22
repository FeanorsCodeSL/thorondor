# The source type selects the text preparation

Web Markdown, other documents and Markdown that is already clean need different preparation before they are chunked. The caller names the kind with `source_type`, and `semantic-chunking-service/chunking/textprep.py` holds the rules, so that a rule for a format can be added without touching the chunker.

Governs [Chunking](../specification/chunking/README.md), [Offsets and exact mode](../specification/chunking/offsets-and-exact-mode.md) and `semantic-chunking-service/chunking/textprep.py`.
