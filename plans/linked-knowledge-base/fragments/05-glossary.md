# Glossary terms of chunking

## Language

### Chunking

**Segment**:
A small piece of a text, at most 50 tokens by default, that the chunker cuts first and never splits again. Chunks are made of adjacent segments.
_Avoid_: chunk (the finished passage), sentence (a segment can hold several or a part of one)

**Chunk**:
A run of adjacent segments of one text that the chunking service returns as one passage, with its size and its offsets.
_Avoid_: segment (the smaller piece a chunk is made of), block

**Token**:
In every size, count and budget of the chunking service, one word between whitespace. It is not a token of a model.
_Avoid_: model token (the unit of a model's tokenizer), character

**Semantic reward**:
The sum of the similarities of every pair of segments inside a chunk. The chunker chooses the boundaries that make the total reward highest.
_Avoid_: score (the relevance that the reranker gives to a passage)

**Strategy version**:
A named, fixed set of chunk sizes, such as `cluster-semantic@1`, that a caller can store to tell whether two chunkings are comparable.
_Avoid_: chunk strategy (the path that made a chunk), model version

**Chunk strategy**:
The path that made a chunk: one segment, the optimizer, the neighbor comparison or grouping by size.
_Avoid_: strategy version (the set of sizes)

**Embedding degraded**:
The state of chunks that were grouped by size alone because the embedding request failed.
_Avoid_: chunker unavailable (no chunks at all), reranker degraded

**Exact mode**:
The way of chunking in which every chunk is an unchanged slice of the text that was sent.
_Avoid_: raw mode

**Verbatim**:
Said of a chunk or a passage whose text equals the source between its two offsets.
_Avoid_: approximate (offsets that only point near the text), quoted

**Golden file**:
A reviewed file of expected chunks that a test compares with the current output, so that a moved boundary fails the test.
_Avoid_: snapshot, fixture (input of a test)
