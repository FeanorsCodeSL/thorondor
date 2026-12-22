# Services install complete dependency locks

`requirements.txt` and `requirements-dev.txt` of the orchestrator and the chunking service name only direct dependencies, so an image built from them can receive other versions of the indirect ones without any change in the repository. Each service therefore keeps `requirements.lock` and `requirements-dev.lock` with the complete set at exact versions, its Dockerfile installs the first, the workflows install the second, and `scripts/check_requirement_locks.py` fails the release guard when a declared package is missing from a lock or has another version there. The reason is that builds are reproducible.

Governs [Engineering](../specification/engineering/README.md), [Quality checks](../specification/engineering/quality-checks.md), [Deployment](../specification/deployment/README.md), [Chunking](../specification/chunking/README.md), `scripts/check_requirement_locks.py`, `orchestrator/Dockerfile` and `semantic-chunking-service/Dockerfile`.
