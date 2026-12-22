# The specification has one folder per area of behavior

The specification describes the system in eight capabilities, search, page fetch, site crawl, chunking, URL safety, agent interface, configurator and deployment, and in the reserved capability engineering. Each owns one area of behavior, and `docs/specification/implementation.md` gives every source path one owner. One capability per source folder was rejected, because it leaves `orchestrator/` with five unrelated behaviors on one page.

Governs [Engineering](../specification/engineering/README.md), [System specification](../specification/README.md), [Implementation map](../specification/implementation.md) and `docs/knowledge-base.json`.
