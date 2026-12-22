# A token is a whitespace-separated word

Every size of the service is a number of tokens, and the service has no tokenizer of a model. It counts whitespace-separated words, so the sizes bound the input of a model only approximately. Replacing the counter with a model tokenizer was rejected for `cluster-semantic@1`, because it moves every chunk boundary: it needs a new strategy version and new golden files, not a silent edit.

Governs [Chunking](../specification/chunking/README.md), [Semantic grouping](../specification/chunking/semantic-grouping.md) and `semantic-chunking-service/chunking/app.py`.
