# Model output needs exact evidence

Schema extraction sends page text to a language model, and that text can hold instructions aimed at the model. The page is labelled as untrusted data under a fixed instruction, and Thorondor checks the answer itself: the object must match the schema, and each value must occur in an excerpt that exists word for word in the cleaned Markdown. The checks are the defence against instructions injected into a page.

Governs [Page fetch](../specification/page-fetch/README.md), [Schema extraction](../specification/page-fetch/schema-extraction.md), `orchestrator/schema_extraction.py`, `orchestrator/schema_contract.py` and `orchestrator/clients/structured_extractor.py`.
