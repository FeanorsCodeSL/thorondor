# Outcomes are closed codes

Agents and the pipelines decide what to do next from how an operation ended. Every outcome, reason and error is therefore a value of a closed list without aliases, declared as an enum or a `Literal`. A message for people is secondary and must not drive control flow. Throttling by a site, missing local capacity, an unsafe address and a local fault keep separate codes, so that a count per code tells them apart.

Governs [Agent interface](../specification/agent-interface/README.md), [Outcome codes](../specification/agent-interface/outcome-codes.md), [Errors and status codes](../specification/agent-interface/errors-and-status-codes.md), `orchestrator/outcome_codes.py` and `orchestrator/models.py`.
