# First-party images run as a non-root user

The three first-party Dockerfiles create the user `appuser` with ID `10001` and switch to it before the start command, and the orchestrator image gives that user `/var/lib/thorondor`, where the volume is mounted. The release guard rejects a first-party Dockerfile without a `USER` line. The reason for this choice was not recorded.

Governs [Deployment](../specification/deployment/README.md), [Compose stacks](../specification/deployment/compose-stacks.md), `orchestrator/Dockerfile`, `semantic-chunking-service/Dockerfile` and `ssrf-proxy/Dockerfile`.
