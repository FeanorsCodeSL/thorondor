# Thorondor schedules no watch

A watch is useful when it runs again and again. Thorondor evaluates it only when a caller sends the request, and has no schedule, notification or follow-up action. Scheduled watches were left out until the life cycle, retention and change detection of the page cache were proven, and a reference project having a scheduler was not accepted as a reason to add one.

Governs [Page fetch](../specification/page-fetch/README.md), [Target watches](../specification/page-fetch/target-watches.md) and `orchestrator/fetch_pipeline.py`.
