# A page change compares text and status

A page can change its text, or keep its text and change its status. The change state compares the hash of the cleaned Markdown and the status code, so that a move from `200` to `404` counts as a change even when no text can be compared.

Governs [Page fetch](../specification/page-fetch/README.md), [Change detection](../specification/page-fetch/change-detection.md) and `orchestrator/fetch_pipeline.py`.
