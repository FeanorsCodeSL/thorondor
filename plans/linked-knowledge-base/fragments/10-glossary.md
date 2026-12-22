# Ticket 10: glossary terms

The heading below is a `###` group under `## Language` in `GLOSSARY.md`.

## Development and checks

**Release guard**:
The check that proves, without starting a container, that the Compose files, image references, dependency locks, copied files, install scripts and documentation of the repository are consistent. It has a Bash and a PowerShell version and runs on every push and pull request.
_Avoid_: CI (the workflows, which run other checks too), smoke test (a live search against a running stack)

**Pipeline seam**:
A place in the search and fetch pipeline where one part can be replaced by another with the same interface.
_Avoid_: plugin (code that a person installs), hook (a callback)

**Fake**:
A deterministic stand-in for a pipeline part that a test uses instead of the real service.
_Avoid_: mock (a recorder of calls)

**Dependency lock**:
The file that lists every direct and indirect package of a service at one exact version.
_Avoid_: requirements (the direct packages only)
