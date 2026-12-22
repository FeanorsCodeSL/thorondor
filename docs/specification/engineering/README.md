# Engineering
[System specification](../README.md)

How to change this repository: the rules to read for each kind of change, when the change is done, and the conventions the code follows. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

The repository's conventions, tests, quality checks and continuous integration, which include the documentation checker `scripts/docs/check_knowledge_base.py`, its configuration `docs/knowledge-base.json` and the release guard that runs it.

## Your change

| Your change | Rules to read | Done when |
|---|---|---|
| Any change | [Documentation governance](../../DOCUMENTATION_GOVERNANCE.md) | The documents the [review triggers](../../DOCUMENTATION_GOVERNANCE.md#review-triggers) name are updated and the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) exit `0` |

## Conventions

The code targets Python 3.13, `orchestrator/interfaces.py` holds a `Protocol` for each replaceable pipeline stage, and `orchestrator/fakes.py` holds the fakes that tests put in their place.

## Architectural decisions

No decision record governs this capability.
