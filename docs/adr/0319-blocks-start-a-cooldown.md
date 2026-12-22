# A block starts a cooldown, never an evasion

A site can answer a crawler with 403 or 429. The host then gets a cooldown that grows with each refusal and honors `Retry-After`, and the crawler keeps its identity. Stealth and challenge evasion, which the reference projects offer, were rejected: a block must not become a reason to evade it.

Governs [Site crawl](../specification/site-crawl/README.md), [Politeness](../specification/site-crawl/politeness.md) and `orchestrator/politeness.py`.
