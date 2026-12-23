# First-party images run as a non-root user

`orchestrator/Dockerfile` creates the user `appuser` with ID `10001`, gives that user `/var/lib/thorondor`, where the volume is mounted, and switches to it before the start command. The release guard rejects a first-party Dockerfile without a `USER` line. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Compose stacks](../specification/deployment/compose-stacks.md) and `orchestrator/Dockerfile`.
