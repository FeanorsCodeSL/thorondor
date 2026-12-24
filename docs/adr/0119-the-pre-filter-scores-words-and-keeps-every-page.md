# The pre-filter scores words and keeps every page

The pre-filter has to choose among the chunks before a model has scored them. It counts the query's words in the text and the page title, and keeps the best chunk of each page before it fills the rest by score. The first design proposed a comparison of embedding vectors instead. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md) and `orchestrator/prefilter.py`.
