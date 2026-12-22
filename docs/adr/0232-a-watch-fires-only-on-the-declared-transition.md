# A watch fires only on the declared transition

Advertisements, recommendations and timestamps change pages all the time, and a caller may act on a watch. The condition is met only when exactly one target is found and it moves from the expected to the desired state. A missing, ambiguous or unsupported target, a failed fetch and a first observation do not meet it, because page noise or an error must not trigger an action.

Governs [Page fetch](../specification/page-fetch/README.md), [Target watches](../specification/page-fetch/target-watches.md), `orchestrator/target_watch.py` and `orchestrator/fetch_pipeline.py`.
