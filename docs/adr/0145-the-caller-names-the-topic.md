# The caller names the topic

Sources such as Stack Overflow and arXiv answer well in their own field and return noise outside it, and their free allowances are small. The discovery stage takes the topic as an argument and asks the sources of a topic only when it is named; without one it is `general`, and only the general sources are asked. Guessing the topic from the words of the query was rejected, because a wrong guess spends an allowance and fills the candidates with noise, while the agent that asks knows its topic. Asking every source for every query was rejected for the same reasons.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `orchestrator/discovery_stage.py` and `orchestrator/source_schedule.py`.
