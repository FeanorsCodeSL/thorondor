# The evidence-quality gate is off by default

The gate drops menus, footers and lists of generic links by a few structural rules. Its benchmark showed no loss of useful evidence, but the examples were written for the benchmark and are not independent evidence. The gate therefore stays off unless the operator sets `EVIDENCE_QUALITY_ENABLED`, and its rules carry the version `evidence-quality@1`.

Governs [Search](../specification/search/README.md), [Passage selection and reranking](../specification/search/passage-selection-and-reranking.md), `orchestrator/evidence_quality.py` and `orchestrator/pipeline.py`.
