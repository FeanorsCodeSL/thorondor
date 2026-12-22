# Page diffs stop at fixed limits

Comparing two texts line by line costs more than linear time. Above a limit of lines or of the product of both line counts, no lines are compared and the caller gets only the counts, marked as truncated. Running the comparison on every page was rejected, because its cost would have no limit.

Governs [Page fetch](../specification/page-fetch/README.md), [Change detection](../specification/page-fetch/change-detection.md) and `orchestrator/diffing.py`.
