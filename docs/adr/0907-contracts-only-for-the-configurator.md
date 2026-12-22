# Only the configurator has product contracts

A product contract says what a person can do and how to confirm it. The `thorondor` command and its dashboard are the one part of Thorondor that a person operates directly, and agents call the rest, so contracts exist only there. A story states only what an existing test proves, and an action without a test has no story. The alternatives were to write the missing tests first, or to keep no contracts at all.

Governs [Engineering](../specification/engineering/README.md), [Configurator](../specification/configurator/README.md), [User stories](../specification/stories.md) and `docs/knowledge-base.json`.
