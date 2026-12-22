# A watch keeps its last found state

A target can disappear for one fetch and come back changed. The last state in which the target was found stays the baseline while the current failure is reported, and the history belongs to the complete watch definition, so that two different watches never share one. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Target watches](../specification/page-fetch/target-watches.md), `orchestrator/fetch_pipeline.py` and `orchestrator/target_watch.py`.
