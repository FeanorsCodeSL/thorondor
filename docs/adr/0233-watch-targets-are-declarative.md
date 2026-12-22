# Watch targets are declarative

A caller must be able to point at one element of a page. The target is a single compound CSS selector, a role with a name, or a text inside a named section. Scripts and regular expressions from the caller were rejected: a pathological pattern could use up the deadline of the request, and no caller code runs on a page.

Governs [Page fetch](../specification/page-fetch/README.md), [Target watches](../specification/page-fetch/target-watches.md), `orchestrator/target_watch.py` and `thorondor_contracts.py`.
