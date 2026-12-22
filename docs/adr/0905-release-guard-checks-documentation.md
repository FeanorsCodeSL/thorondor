# The release guard runs the documentation checker

The documentation is a set of linked pages whose links, required sections and source map can break with any change. `scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1` run `scripts/docs/check_knowledge_base.py` after the lock check, so the workflows `release-guard` and `publish-images` fail on broken documentation. Listing the checker only among the Gate 1 commands was rejected, because nothing enforces it there.

Governs [Engineering](../specification/engineering/README.md), [Quality checks](../specification/engineering/quality-checks.md), `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1` and `scripts/docs/check_knowledge_base.py`.
