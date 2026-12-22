# URL diagnostics keep selected URLs first

A search can discover more URLs than the diagnostics list holds. The list takes the selected URLs first and fills the rest with filtered ones, so the decisions that shaped the answer stay visible however many URLs were filtered. The omitted entries are counted per reason.

Governs [Search](../specification/search/README.md), [URL selection](../specification/search/url-selection.md) and `orchestrator/pipeline.py`.
